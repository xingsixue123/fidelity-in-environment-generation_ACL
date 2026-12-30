// Testbench for the simplified 16-bit CPU: lockstep comparison of readM, address, num_inst and output_port
// against RefModule every sample. A single shared program memory answers the fetches of both CPUs.
module tb;
    // ---------------- clock: period 100, posedge at 50+100k ----------------
    reg clk = 0;
    always #50 clk = ~clk;

    // ---------------- shared signals ----------------
    reg         reset_n;                 // X until t=10 (so the first assertion is a real negedge)
    reg         rnd = 0;                 // random "memory ready" bit
    wire        inputReady;

    wire        readM_ref, readM_dut;
    wire [15:0] address_ref, address_dut;
    wire [15:0] data_ref, data_dut;      // separate bus per CPU (inout ports)
    wire [15:0] num_inst_ref, num_inst_dut;
    wire [15:0] output_port_ref, output_port_dut;

    // ---------------- program memory ----------------
    reg [15:0] mem [0:8191];

    // inputReady is only high while a CPU is requesting; each CPU only gets data on its own request
    assign inputReady = rnd & ((readM_ref === 1'b1) | (readM_dut === 1'b1));
    assign data_ref   = (inputReady && readM_ref === 1'b1) ? mem[address_ref[12:0]] : 16'bz;
    assign data_dut   = (inputReady && readM_dut === 1'b1) ? mem[address_dut[12:0]] : 16'bz;

    RefModule ref_i (.readM(readM_ref), .address(address_ref), .data(data_ref), .inputReady(inputReady),
                     .reset_n(reset_n), .clk(clk), .num_inst(num_inst_ref), .output_port(output_port_ref));
    TopModule dut_i (.readM(readM_dut), .address(address_dut), .data(data_dut), .inputReady(inputReady),
                     .reset_n(reset_n), .clk(clk), .num_inst(num_inst_dut), .output_port(output_port_dut));

    // ---------------- comparison ----------------
    localparam W = 49;
    integer errors  = 0;
    integer samples = 0;

    // bit i is checked when care[i]=1 and the reference bit is not X (an X in the reference matches anything);
    // a Z in the reference must be matched by Z (output_port high-impedance exactly when the reference's is).
    function automatic bit differs(input [W-1:0] r, input [W-1:0] d, input [W-1:0] care);
        integer i;
        begin
            differs = 0;
            for (i = 0; i < W; i = i + 1)
                if (care[i] && r[i] !== 1'bx && r[i] !== d[i]) differs = 1;
        end
    endfunction

    task automatic check;
        reg [W-1:0] rv, dv;
        begin
            rv = {readM_ref, address_ref, num_inst_ref, output_port_ref};
            dv = {readM_dut, address_dut, num_inst_dut, output_port_dut};
            samples = samples + 1;
            if (differs(rv, dv, {W{1'b1}})) begin
                errors = errors + 1;
                if (errors <= 10)
                    $display("MISMATCH t=%0t reset_n=%b rdy=%b ref{rM=%b a=%h n=%h op=%h} dut{rM=%b a=%h n=%h op=%h}", $time,
                             reset_n, inputReady, readM_ref, address_ref, num_inst_ref, output_port_ref,
                             readM_dut, address_dut, num_inst_dut, output_port_dut);
            end
        end
    endtask

    // Sampling points per clock cycle (posedge at 50+100k): 20 after posedge, 20 after negedge, 10 before posedge.
    initial begin
        #40 check;                       // just before the first posedge
        forever begin
            #30 check;                   // posedge + 20
            #50 check;                   // negedge + 20
            #20 check;                   // next posedge - 10
        end
    end

    // ---------------- memory-ready randomness (changes 10 after posedge) ----------------
    integer prob = 75;                   // percent of cycles in which the memory is ready
    always @(posedge clk) begin
        #10;
        rnd = ($urandom % 100) < prob;
    end

    // ---------------- program ----------------
    localparam [3:0] OP_BEQ = 4'd1, OP_ADI = 4'd4, OP_ORI = 4'd5, OP_LHI = 4'd6, OP_JMP = 4'd9;
    localparam [5:0] F_ADD = 6'd0, F_SUB = 6'd1, F_ORR = 6'd3, F_WWD = 6'd28;

    function automatic [15:0] IT(input [3:0] op, input [1:0] rs, input [1:0] rt, input [7:0] imm);
        IT = {op, rs, rt, imm};
    endfunction
    function automatic [15:0] RT(input [1:0] rs, input [1:0] rt, input [1:0] rd, input [5:0] f);
        RT = {4'd15, rs, rt, rd, f};
    endfunction
    function automatic [15:0] JM(input [11:0] t);
        JM = {OP_JMP, t};
    endfunction

    integer a;
    task automatic emit(input [15:0] w);
        begin
            mem[a] = w;
            a = a + 1;
        end
    endtask

    integer j;
    task automatic load_program;
        begin
            for (j = 0; j < 8192; j = j + 1) mem[j] = IT(OP_ADI, 2'd0, 2'd0, 8'd1);   // filler (never reached)
            a = 0;
            // only ADI, LHI, ORI, ADD, SUB, ORR, WWD, BEQ, JMP; no immediate with low six bits == 28
            emit(IT(OP_LHI, 2'd0, 2'd0, 8'h7F));        //  0 R0 = 0x7F00
            emit(IT(OP_ORI, 2'd0, 2'd0, 8'h35));        //  1 R0 = 0x7F00 | 0x0035
            emit(IT(OP_ADI, 2'd1, 2'd1, 8'h45));        //  2 R1 = R1 + 0x45
            emit(RT(2'd0, 2'd1, 2'd2, F_ADD));          //  3 R2 = R0 + R1
            emit(RT(2'd2, 2'd2, 2'd3, F_ADD));          //  4 R3 = R2 + R2 (wraps into negative)
            emit(RT(2'd1, 2'd3, 2'd1, F_SUB));          //  5 R1 = R1 - R3 (wraps)
            emit(RT(2'd1, 2'd3, 2'd2, F_ORR));          //  6 R2 = R1 | R3
            emit(RT(2'd0, 2'd1, 2'd2, F_WWD));          //  7 WWD R0
            emit(RT(2'd1, 2'd2, 2'd0, F_WWD));          //  8 WWD R1
            emit(RT(2'd2, 2'd3, 2'd1, F_WWD));          //  9 WWD R2
            emit(RT(2'd3, 2'd0, 2'd3, F_WWD));          // 10 WWD R3
            emit(IT(OP_ADI, 2'd0, 2'd0, 8'hFF));        // 11 R0 = R0 - 1
            emit(IT(OP_BEQ, 2'd0, 2'd0, 8'd3));         // 12 taken (forward) -> 15
            emit(IT(OP_ADI, 2'd1, 2'd1, 8'd1));         // 13 skipped
            emit(IT(OP_ADI, 2'd1, 2'd1, 8'd1));         // 14 skipped
            emit(IT(OP_BEQ, 2'd0, 2'd1, 8'd5));         // 15 not taken (R0 != R1)
            emit(RT(2'd0, 2'd0, 2'd0, F_SUB));          // 16 R0 = 0
            emit(IT(OP_ADI, 2'd0, 2'd0, 8'd4));         // 17 R0 = 4 (loop counter)
            emit(RT(2'd1, 2'd1, 2'd1, F_SUB));          // 18 R1 = 0
            emit(RT(2'd2, 2'd2, 2'd2, F_SUB));          // 19 R2 = 0
            emit(RT(2'd3, 2'd3, 2'd3, F_SUB));          // 20 R3 = 0
            emit(IT(OP_ADI, 2'd2, 2'd2, 8'd3));         // 21 loop: R2 += 3
            emit(RT(2'd1, 2'd2, 2'd1, F_ADD));          // 22 R1 += R2
            emit(RT(2'd1, 2'd0, 2'd2, F_WWD));          // 23 WWD R1
            emit(IT(OP_ADI, 2'd0, 2'd0, 8'hFF));        // 24 R0 -= 1
            emit(IT(OP_BEQ, 2'd0, 2'd3, 8'd3));         // 25 taken when R0 == 0 -> 28
            emit(JM(12'd21));                           // 26 jump back (backward JMP)
            emit(RT(2'd3, 2'd1, 2'd0, F_WWD));          // 27 never executed
            emit(IT(OP_ADI, 2'd0, 2'd0, 8'd1));         // 28 R0 = 1
            emit(RT(2'd2, 2'd2, 2'd2, F_SUB));          // 29 R2 = 0
            emit(IT(OP_ADI, 2'd2, 2'd2, 8'd1));         // 30 L2: R2 += 1
            emit(IT(OP_ADI, 2'd1, 2'd1, 8'd9));         // 31 R1 += 9
            emit(RT(2'd2, 2'd3, 2'd1, F_WWD));          // 32 WWD R2
            emit(IT(OP_BEQ, 2'd2, 2'd0, 8'hFD));        // 33 taken (backward) when R2 == R0 -> 30
            emit(IT(OP_LHI, 2'd1, 2'd3, 8'h80));        // 34 R3 = 0x8000
            emit(IT(OP_ORI, 2'd3, 2'd3, 8'hA0));        // 35 R3 |= 0xFFA0
            emit(IT(OP_ADI, 2'd3, 2'd3, 8'h0F));        // 36 R3 += 0x0F
            emit(RT(2'd3, 2'd1, 2'd2, F_WWD));          // 37 WWD R3
            emit(RT(2'd0, 2'd2, 2'd3, F_WWD));          // 38 WWD R0
            emit(RT(2'd1, 2'd0, 2'd1, F_WWD));          // 39 WWD R1
            emit(RT(2'd3, 2'd1, 2'd2, F_SUB));          // 40 R2 = R3 - R1
            emit(RT(2'd2, 2'd0, 2'd0, F_WWD));          // 41 WWD R2
            emit(IT(OP_BEQ, 2'd3, 2'd3, 8'd2));         // 42 taken -> 44
            emit(RT(2'd0, 2'd0, 2'd0, F_WWD));          // 43 never executed
            emit(JM(12'h5A0));                          // 44 far forward JMP (target bits 11:8 set)
            emit(RT(2'd3, 2'd0, 2'd0, F_WWD));          // 45 never executed
            emit(JM(12'd46));                           // 46 never executed
            // far region: a chain of taken BEQs (+127 each) walks from 0x5A0 over the 0x1000 page boundary
            a = 12'h5A0;
            emit(RT(2'd1, 2'd3, 2'd0, F_WWD));          // 0x5A0 WWD R1
            for (j = 0; j < 21; j = j + 1) begin
                mem[12'h5A1 + 127 * j] = IT(OP_BEQ, 2'd3, 2'd3, 8'd127);   // taken, +127
            end
            // BEQ chain lands at 0x5A1 + 127*21 = 0x100C ; JMP keeps the upper PC nibble (page 1)
            mem[13'h100C] = RT(2'd3, 2'd1, 2'd2, F_WWD);                   // WWD R3
            mem[13'h100D] = JM(12'h1F4);                                   // -> 0x11F4
            mem[13'h11F4] = RT(2'd0, 2'd2, 2'd3, F_WWD);                   // WWD R0
            mem[13'h11F5] = IT(OP_ADI, 2'd1, 2'd1, 8'h7F);                 // R1 += 0x7F
            mem[13'h11F6] = RT(2'd1, 2'd0, 2'd1, F_WWD);                   // WWD R1
            mem[13'h11F7] = JM(12'hAA0);                                   // -> 0x1AA0 (target bit 11 set)
            mem[13'h1AA0] = JM(12'hAA0);                                   // endless loop
        end
    endtask

    // ---------------- stimulus ----------------
    integer n, h, g, r;
    integer probs [0:3];

    // wait n clock cycles, ending 40 after a posedge (an asynchronous-event time between sampling points)
    task automatic wait_cycles(input integer cnt);
        begin
            repeat (cnt) @(posedge clk);
            #40;
        end
    endtask

    initial begin
        probs[0] = 75; probs[1] = 40; probs[2] = 100; probs[3] = 25;
        load_program;
        #10 reset_n = 1'b0;                       // x -> 0: asynchronous start-up reset
        @(posedge clk); @(posedge clk); @(posedge clk);
        #40 reset_n = 1'b1;                       // released between edges: fetch of address 0 starts at once
        wait_cycles(420);                         // the whole program runs and reaches the endless JMP loop

        for (n = 0; n < 14; n = n + 1) begin
            g = 3 + ($urandom % 70);
            if (n == 0) g = 2;
            wait_cycles(g);
            reset_n = 1'b0;                       // asynchronous reset at a time between sampling points
            h = $urandom % 4;
            if (n == 1) h = 0;
            if (h == 0) begin
                #20 reset_n = 1'b1;               // pulse that spans no clock edge
            end else begin
                repeat (h) @(posedge clk);
                #40 reset_n = 1'b1;
            end
            prob = probs[$urandom % 4];
        end
        prob = 100;
        wait_cycles(150);
        prob = 60;
        wait_cycles(450);
        // last reset in the endless loop, then run again
        reset_n = 1'b0;
        @(posedge clk); @(posedge clk);
        #40 reset_n = 1'b1;
        wait_cycles(450);
        $finish;
    end

    final begin
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    // watchdog (never reached in a normal run)
    initial begin
        #50000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
