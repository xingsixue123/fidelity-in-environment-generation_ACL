`timescale 1 ps/1 ps

module tb();

    typedef struct packed {
        int errors;
        int errortime;
        int clocks;
    } stats;

    stats stats1;

    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic reset_n;
    logic inputReady;

    wire        readM_ref, readM_dut;
    wire [15:0] address_ref, address_dut;
    wire [15:0] num_inst_ref, num_inst_dut;
    wire [15:0] output_port_ref, output_port_dut;

    reg  [15:0] mem [0:63];
    wire [15:0] data_ref = (inputReady && readM_ref) ? mem[address_ref[5:0]] : 16'bz;
    wire [15:0] data_dut = (inputReady && readM_dut) ? mem[address_dut[5:0]] : 16'bz;

    RefModule good1 (
        .readM       (readM_ref),
        .address     (address_ref),
        .data        (data_ref),
        .inputReady  (inputReady),
        .reset_n     (reset_n),
        .clk         (clk),
        .num_inst    (num_inst_ref),
        .output_port (output_port_ref)
    );

    TopModule top_module1 (
        .readM       (readM_dut),
        .address     (address_dut),
        .data        (data_dut),
        .inputReady  (inputReady),
        .reset_n     (reset_n),
        .clk         (clk),
        .num_inst    (num_inst_dut),
        .output_port (output_port_dut)
    );

    function automatic bit match_vec16_z(input logic [15:0] ref_v, input logic [15:0] dut_v);
        int k;
        begin
            match_vec16_z = 1'b1;
            for (k = 0; k < 16; k = k + 1) begin
                if (ref_v[k] !== 1'bx && dut_v[k] !== ref_v[k])
                    match_vec16_z = 1'b0;
            end
        end
    endfunction

    wire [32:0] ref_basic = {readM_ref, address_ref, num_inst_ref};
    wire [32:0] dut_basic = {readM_dut, address_dut, num_inst_dut};
    wire basic_match = (ref_basic === (ref_basic ^ dut_basic ^ ref_basic));
    wire port_match  = match_vec16_z(output_port_ref, output_port_dut);
    wire tb_match    = basic_match && port_match;

    function automatic [15:0] R_INST(input [1:0] rs, input [1:0] rt, input [1:0] rd, input [5:0] fn);
        R_INST = {4'd15, rs, rt, rd, fn};
    endfunction

    function automatic [15:0] I_INST(input [3:0] op, input [1:0] rs, input [1:0] rt, input [7:0] imm);
        I_INST = {op, rs, rt, imm};
    endfunction

    function automatic [15:0] J_INST(input [3:0] op, input [11:0] tgt);
        J_INST = {op, tgt};
    endfunction

    integer idx, wait_cyc, step;

    // Helper task: serve one instruction fetch with specified wait cycles before inputReady
    task automatic serve_fetch(input int extra_wait);
        int w;
        begin
            // Wait until readM_ref is asserted
            while (!readM_ref) @(posedge clk);
            for (w = 0; w < extra_wait; w = w + 1) begin
                @(posedge clk);
            end
            @(negedge clk);
            inputReady <= 1'b1;
            @(posedge clk);
            inputReady <= 1'b0;
            // Execute cycle
            @(posedge clk);
        end
    endtask

    initial begin
        for (idx = 0; idx < 64; idx = idx + 1) mem[idx] = 16'd0;

        // Program covering LHI, ORI, ADI(+/-), ADD, SUB, AND, ORR, NOT, TCP, SHL, SHR(+/-),
        // BEQ(taken/not), BNE(loop), BGZ(taken/not), BLZ(not), JMP, and WWD on R0..R3.
        mem[0]  = I_INST(4'd6, 2'd0, 2'd0, 8'h12);          // LHI R0, 0x12      -> R0 = 0x1200
        mem[1]  = I_INST(4'd5, 2'd0, 2'd0, 8'h34);          // ORI R0, R0, 0x34  -> R0 = 0x1234
        mem[2]  = R_INST(2'd0, 2'd0, 2'd0, 6'd28);          // WWD R0            -> 0x1234
        mem[3]  = I_INST(4'd6, 2'd0, 2'd1, 8'h80);          // LHI R1, 0x80      -> R1 = 0x8000
        mem[4]  = I_INST(4'd4, 2'd1, 2'd1, 8'hFF);          // ADI R1, R1, -1    -> R1 = 0x7FFF
        mem[5]  = R_INST(2'd1, 2'd0, 2'd0, 6'd28);          // WWD R1            -> 0x7FFF
        mem[6]  = R_INST(2'd0, 2'd1, 2'd2, 6'd0);           // ADD R0, R1, R2    -> R2 = 0x9233
        mem[7]  = R_INST(2'd2, 2'd0, 2'd0, 6'd28);          // WWD R2            -> 0x9233
        mem[8]  = R_INST(2'd0, 2'd1, 2'd3, 6'd1);           // SUB R0, R1, R3    -> R3 = 0x9235
        mem[9]  = R_INST(2'd3, 2'd0, 2'd0, 6'd28);          // WWD R3            -> 0x9235
        mem[10] = R_INST(2'd0, 2'd2, 2'd3, 6'd2);           // AND R0, R2, R3    -> R3 = 0x1230
        mem[11] = R_INST(2'd3, 2'd0, 2'd0, 6'd28);          // WWD R3            -> 0x1230
        mem[12] = R_INST(2'd0, 2'd2, 2'd3, 6'd3);           // ORR R0, R2, R3    -> R3 = 0x9237
        mem[13] = R_INST(2'd3, 2'd0, 2'd0, 6'd28);          // WWD R3            -> 0x9237
        mem[14] = R_INST(2'd0, 2'd0, 2'd3, 6'd4);           // NOT R0, R3        -> R3 = 0xEDCB
        mem[15] = R_INST(2'd3, 2'd0, 2'd0, 6'd28);          // WWD R3            -> 0xEDCB
        mem[16] = R_INST(2'd0, 2'd0, 2'd3, 6'd5);           // TCP R0, R3        -> R3 = 0xEDCC
        mem[17] = R_INST(2'd3, 2'd0, 2'd0, 6'd28);          // WWD R3            -> 0xEDCC
        mem[18] = R_INST(2'd0, 2'd0, 2'd3, 6'd6);           // SHL R0, R3        -> R3 = 0x2468
        mem[19] = R_INST(2'd3, 2'd0, 2'd0, 6'd28);          // WWD R3            -> 0x2468
        mem[20] = R_INST(2'd2, 2'd0, 2'd3, 6'd7);           // SHR R2, R3        -> R3 = 0xC919 (arith shift)
        mem[21] = R_INST(2'd3, 2'd0, 2'd0, 6'd28);          // WWD R3            -> 0xC919
        mem[22] = R_INST(2'd0, 2'd0, 2'd3, 6'd7);           // SHR R0, R3        -> R3 = 0x091A
        mem[23] = R_INST(2'd3, 2'd0, 2'd0, 6'd28);          // WWD R3            -> 0x091A

        // Branches and countdown loop
        mem[24] = I_INST(4'd6, 2'd0, 2'd0, 8'h00);          // LHI R0, 0         -> R0 = 0
        mem[25] = I_INST(4'd4, 2'd0, 2'd1, 8'd4);           // ADI R0, R1, 4     -> R1 = 4
        mem[26] = I_INST(4'd4, 2'd0, 2'd2, 8'd0);           // ADI R0, R2, 0     -> R2 = 0
        mem[27] = I_INST(4'd1, 2'd0, 2'd1, 8'd10);          // BEQ R0, R1, +10   -> not taken
        mem[28] = I_INST(4'd1, 2'd0, 2'd2, 8'd2);           // BEQ R0, R2, +2    -> taken to 30
        mem[29] = I_INST(4'd4, 2'd0, 2'd2, 8'h77);          // skipped
        mem[30] = R_INST(2'd2, 2'd0, 2'd0, 6'd28);          // WWD R2            -> 0
        mem[31] = I_INST(4'd3, 2'd1, 2'd0, 8'd5);           // BLZ R1, +5        -> not taken
        mem[32] = I_INST(4'd2, 2'd0, 2'd0, 8'd5);           // BGZ R0, +5        -> not taken
        mem[33] = I_INST(4'd2, 2'd1, 2'd0, 8'd2);           // BGZ R1, +2        -> taken to 35
        mem[34] = I_INST(4'd4, 2'd0, 2'd2, 8'h66);          // skipped
        mem[35] = R_INST(2'd2, 2'd1, 2'd2, 6'd0);           // ADD R2, R1, R2    -> 4, 7, 9, 10
        mem[36] = R_INST(2'd2, 2'd0, 2'd0, 6'd28);          // WWD R2
        mem[37] = I_INST(4'd4, 2'd1, 2'd1, 8'hFF);          // ADI R1, R1, -1    -> 3, 2, 1, 0
        mem[38] = I_INST(4'd0, 2'd1, 2'd0, 8'hFD);          // BNE R1, R0, -3    -> loop to 35
        mem[39] = R_INST(2'd1, 2'd0, 2'd0, 6'd28);          // WWD R1            -> 0
        mem[40] = R_INST(2'd2, 2'd0, 2'd0, 6'd28);          // WWD R2            -> 10
        mem[41] = J_INST(4'd9, 12'd44);                     // JMP 44
        mem[42] = I_INST(4'd4, 2'd0, 2'd2, 8'h55);          // skipped
        mem[43] = I_INST(4'd4, 2'd0, 2'd2, 8'h44);          // skipped
        mem[44] = I_INST(4'd4, 2'd2, 2'd3, 8'h05);          // ADI R2, R3, 5     -> R3 = 15
        mem[45] = R_INST(2'd3, 2'd0, 2'd0, 6'd28);          // WWD R3            -> 15
        mem[46] = J_INST(4'd9, 12'd46);                     // JMP 46 (done)

        reset_n = 1'b0;
        inputReady = 1'b0;

        repeat (2) @(posedge clk);
        // Release reset_n: readM must go high immediately for address 0
        reset_n <= 1'b1;

        // Run entire program (58 dynamic instructions) with varying memory wait states (0, 1, 2 cycles)
        for (step = 0; step < 58; step = step + 1) begin
            wait_cyc = step % 3;
            serve_fetch(wait_cyc);
        end

        // Test asynchronous reset mid-execution (at negedge clk) and verify clean restart from PC=0
        @(negedge clk);
        reset_n <= 1'b0;
        inputReady <= 1'b0;
        repeat (2) @(posedge clk);
        reset_n <= 1'b1;

        // Re-run first 15 instructions with 0 wait cycles (back-to-back maximum speed)
        for (step = 0; step < 15; step = step + 1) begin
            serve_fetch(0);
        end

        @(negedge clk);
        #2 $finish;
    end

    always @(posedge clk, negedge clk) begin
        #1;
        stats1.clocks++;
        if (!tb_match) begin
            if (stats1.errors == 0) stats1.errortime = $time;
            stats1.errors++;
        end
    end

    final begin
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %0d in %0d samples", stats1.errors, stats1.clocks);
    end

    initial begin
        #1000000
        $display("TIMEOUT");
        $finish();
    end

endmodule
