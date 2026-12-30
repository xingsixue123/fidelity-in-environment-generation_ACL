`timescale 1ns/1ps

// cpu_top testbench: lock-step comparison of the reference and the design.
//  * One shared instruction-memory model serves both CPUs (instruction words come from one image).  It answers the
//    reference's fetch requests; the design's request is served only when the design requests and the reference does not.
//    Fetch latency (readM high until inputReady) is varied pseudo-randomly between 0 and 2 extra cycles.
//  * The program only contains ADI, LHI, ORI, ADD, SUB, ORR, WWD, BEQ and JMP (no loads/stores, no instruction whose
//    low six immediate bits equal the WWD function code, no BGZ/BLZ/JAL/JRL/JPR/HLT/RWD/ENI/DSI), ends in an endless
//    JMP-to-self loop and is run three times (start-up reset, plus mid-run asynchronous resets at arbitrary offsets).
//  * readM, address, num_inst and output_port (z exactly where the reference is z) are compared at +0.5, +2, +5.5 and +9.5 ns
//    after every rising edge (rising edges at 5, 15, ... ns).
// The provided modules Control, RF and ALU must exist in the submission (dummy instances below).
module tb;
    reg clk = 1'b0;
    always #5 clk = ~clk;

    reg reset_n;

    wire        readM_ref, readM_dut;
    wire [15:0] address_ref, address_dut;
    wire [15:0] num_inst_ref, num_inst_dut;
    wire [15:0] output_port_ref, output_port_dut;
    wire [15:0] data_ref, data_dut;
    wire        inputReady;

    RefModule ref_i (.readM(readM_ref), .address(address_ref), .data(data_ref), .inputReady(inputReady),
                     .reset_n(reset_n), .clk(clk), .num_inst(num_inst_ref), .output_port(output_port_ref));
    TopModule dut_i (.readM(readM_dut), .address(address_dut), .data(data_dut), .inputReady(inputReady),
                     .reset_n(reset_n), .clk(clk), .num_inst(num_inst_dut), .output_port(output_port_dut));

    // The submission has to contain the provided modules with their ports (never used for any comparison).
    Control tb_chk_control (.opcode(4'd0), .func(6'd0), .RegDst(), .Jump(), .Branch(), .MemRead(), .MemtoReg(),
                            .ALUOp(), .MemWrite(), .ALUSrc(), .RegWrite(), .OpenPort());
    RF      tb_chk_rf      (.write(1'b0), .clk(clk), .reset_n(reset_n), .addr1(2'd0), .addr2(2'd0), .addr3(2'd0),
                            .data1(), .data2(), .data3(16'd0));
    ALU     tb_chk_alu     (.A(16'd0), .B(16'd0), .OP(4'd0), .C(), .bcond());

    // ---------------- comparison ----------------
    integer errors = 0, samples = 0;
    integer err_readM = 0, err_address = 0, err_num = 0, err_port = 0;

    function automatic bit bad_bits(input logic [255:0] r, input logic [255:0] d, input int w);
        bad_bits = 1'b0;
        for (int i = 0; i < w; i++)
            if (r[i] !== 1'bx && r[i] !== d[i]) bad_bits = 1'b1;
    endfunction

    task automatic check;
        bit e;
        e = 1'b0;
        if (bad_bits(readM_ref, readM_dut, 1))               begin e = 1'b1; err_readM++;   end
        if (bad_bits(address_ref, address_dut, 16))          begin e = 1'b1; err_address++; end
        if (bad_bits(num_inst_ref, num_inst_dut, 16))        begin e = 1'b1; err_num++;     end
        if (bad_bits(output_port_ref, output_port_dut, 16))  begin e = 1'b1; err_port++;    end
        samples++;
        if (e) errors++;
    endtask

    always @(posedge clk) begin
        #0.5 check();
        #1.5 check();
        #3.5 check();
        #4.0 check();
    end

    // ---------------- pseudo random numbers ----------------
    reg [31:0] lfsr_p = 32'h5eed1234;     // program generation
    reg [31:0] lfsr_m = 32'h0badcafe;     // memory latency
    function automatic [31:0] rnd_p(input int dummy);
        reg [31:0] x;
        begin x = lfsr_p; x = x ^ (x << 13); x = x ^ (x >> 17); x = x ^ (x << 5); lfsr_p = x; rnd_p = x; end
    endfunction
    function automatic [31:0] rnd_m(input int dummy);
        reg [31:0] x;
        begin x = lfsr_m; x = x ^ (x << 13); x = x ^ (x >> 17); x = x ^ (x << 5); lfsr_m = x; rnd_m = x; end
    endfunction

    // ---------------- shared instruction memory ----------------
    reg [15:0] imem [0:4095];
    wire        req_ref = (readM_ref === 1'b1);
    wire        req_dut = (readM_dut === 1'b1);
    wire        serve   = req_ref | req_dut;
    wire [15:0] saddr   = req_ref ? address_ref : address_dut;
    reg  [1:0]  waitc = 2'd0;
    reg  [1:0]  lat   = 2'd0;
    wire        ready   = serve && (waitc >= lat);
    assign inputReady = ready;
    assign data_ref   = ready ? imem[saddr[11:0]] : 16'bz;
    assign data_dut   = ready ? imem[saddr[11:0]] : 16'bz;

    always @(posedge clk) begin
        if (serve && !ready) waitc <= waitc + 2'd1;
        else begin
            waitc <= 2'd0;
            case (rnd_m(0) >> 12 & 7)
                0, 1, 2:  lat <= 2'd0;
                3, 4:     lat <= 2'd1;
                default:  lat <= 2'd2;
            endcase
        end
    end

    // ---------------- tiny assembler ----------------
    integer pa;
    function automatic [15:0] fR(input [1:0] rs, input [1:0] rt, input [1:0] rd, input [5:0] func);
        fR = {4'd15, rs, rt, rd, func};
    endfunction
    function automatic [15:0] fI(input [3:0] op, input [1:0] rs, input [1:0] rt, input [7:0] imm);
        fI = {op, rs, rt, imm};
    endfunction
    task automatic emit(input [15:0] w);
        begin imem[pa] = w; pa = pa + 1; end
    endtask
    // mnemonics
    task automatic ADD(input [1:0] rd, input [1:0] rs, input [1:0] rt); emit(fR(rs, rt, rd, 6'd0));  endtask
    task automatic SUB(input [1:0] rd, input [1:0] rs, input [1:0] rt); emit(fR(rs, rt, rd, 6'd1));  endtask
    task automatic ORR(input [1:0] rd, input [1:0] rs, input [1:0] rt); emit(fR(rs, rt, rd, 6'd3));  endtask
    task automatic WWD(input [1:0] rs);                                 emit(fR(rs, 2'd0, 2'd0, 6'd28)); endtask
    task automatic ADI(input [1:0] rt, input [1:0] rs, input [7:0] imm); emit(fI(4'd4, rs, rt, imm)); endtask
    task automatic ORI(input [1:0] rt, input [1:0] rs, input [7:0] imm); emit(fI(4'd5, rs, rt, imm)); endtask
    task automatic LHI(input [1:0] rt, input [7:0] imm);                emit(fI(4'd6, 2'd0, rt, imm)); endtask
    task automatic BEQ(input [1:0] rs, input [1:0] rt, input [7:0] imm); emit(fI(4'd1, rs, rt, imm)); endtask
    task automatic JMP(input [11:0] t);                                 emit({4'd9, t}); endtask

    // immediate whose low six bits are not the WWD function code (28)
    function automatic [7:0] safe_imm(input [7:0] v);
        safe_imm = (v[5:0] == 6'd28) ? (v ^ 8'd1) : v;
    endfunction

    integer l1, l2, l3, i, k, sel;
    reg [1:0] ra, rb, rc;
    reg [7:0] iv;

    task automatic build_program;
        begin
            for (i = 0; i < 4096; i = i + 1) imem[i] = 16'h0000;
            pa = 0;
            // ---- directed part: arithmetic / logic / WWD ----
            ADI(1, 0, 8'd5);            // r1 = 5
            ADI(2, 0, 8'hFD);           // r2 = -3
            ADD(3, 1, 2);  WWD(3);      // 2
            SUB(3, 2, 1);  WWD(3);      // -8
            SUB(3, 1, 2);  WWD(3);      // 8
            LHI(3, 8'hA5); WWD(3);      // 0xA500
            ORI(1, 3, 8'h12); WWD(1);   // 0xA512
            ORR(2, 1, 2);  WWD(2);      // 0xA512 | 0xFFFD
            ADI(1, 1, 8'h7F); WWD(1);
            ADI(1, 1, 8'h80); WWD(1);
            ADI(2, 2, 8'hFF); WWD(2);
            LHI(0, 8'h81); WWD(0);      // write register 0 (an ordinary register), then clear it again
            ORI(1, 0, 8'h55); WWD(1);
            SUB(0, 0, 0);  WWD(0);
            ADD(1, 1, 1);  WWD(1);
            ADD(2, 1, 3);  WWD(2);
            ORR(3, 3, 3);  WWD(3);
            SUB(2, 2, 2);  WWD(2);
            ADI(3, 3, 8'h01); WWD(3);
            ADI(1, 0, 8'h7F);  ADI(2, 0, 8'h01); ADD(3, 1, 1); ADD(3, 3, 3); WWD(3);   // wraps / sign changes
            SUB(3, 2, 1); WWD(3); SUB(3, 3, 3); WWD(3);
            // ---- loop 1: BEQ not taken until the counter is zero, backward taken BEQ ----
            ADI(1, 0, 8'd6);
            ADI(2, 0, 8'd0);
            l1 = pa;
            ADD(2, 2, 1);
            WWD(2);
            ADI(1, 1, 8'hFF);
            BEQ(1, 0, 8'd2);            // exit forward when r1 == 0
            BEQ(0, 0, l1 - pa);         // backward, always taken
            WWD(1);
            // ---- loop 2: JMP backward ----
            ADI(3, 0, 8'd3);
            l2 = pa;
            WWD(3);
            ADI(3, 3, 8'hFF);
            BEQ(3, 0, 8'd2);
            JMP(l2);
            WWD(3);
            // ---- forward branches / jumps ----
            BEQ(0, 0, 8'd1);            // taken but the target is the next instruction
            ADI(1, 0, 8'd9);
            BEQ(0, 1, 8'd2);            // r0 = 0, r1 = 9: not taken
            ADI(2, 0, 8'd77);           // executed
            BEQ(0, 0, 8'd2);            // taken: skips the next instruction
            ADI(2, 0, 8'd99);           // skipped
            WWD(1); WWD(2);
            JMP(pa + 3);                // skip two instructions
            ADI(1, 0, 8'd1);
            ADI(2, 0, 8'd2);
            WWD(1); WWD(2);
            // ---- random part (forward-only control flow) ----
            for (k = 0; k < 520; k = k + 1) begin
                sel = (rnd_p(0) >> 7) % 20;
                ra = rnd_p(0) >> 9; rb = rnd_p(0) >> 11; rc = rnd_p(0) >> 13;
                iv = rnd_p(0) >> 5;
                case (sel)
                    0, 1, 2:   ADD(rc, ra, rb);
                    3, 4:      SUB(rc, ra, rb);
                    5, 6:      ORR(rc, ra, rb);
                    7, 8, 9:   ADI(rb, ra, safe_imm(iv));
                    10, 11:    ORI(rb, ra, safe_imm({1'b0, iv[6:0]}));
                    12, 13:    LHI(rb, safe_imm(iv));
                    14, 15, 16: WWD(ra);
                    17, 18: begin
                        if (((rnd_p(0) >> 4) & 3) == 0) rb = ra;
                        BEQ(ra, rb, 8'd1 + ((rnd_p(0) >> 6) % 3));
                    end
                    default:   JMP(pa + 1 + ((rnd_p(0) >> 6) % 4));
                endcase
            end
            // ---- tail: every forward target above lands here, program ends in an endless loop ----
            WWD(0); WWD(1); WWD(2); WWD(3);
            ADD(1, 1, 2); WWD(1);
            l3 = pa;
            JMP(l3);
            JMP(l3);
        end
    endtask

    // ---------------- stimulus ----------------
    initial begin
        reset_n = 1'b1;
        build_program;
        #2 reset_n = 1'b0;                   // asynchronous assertion before the first edge
        repeat (3) @(posedge clk);
        #1 reset_n = 1'b1;                   // released 1 ns after an edge: fetch of address 0 starts at once
        repeat (600) @(posedge clk);
        #3.3 reset_n = 1'b0;                 // mid-run reset between edges
        #22.1 reset_n = 1'b1;                // released between edges
        repeat (3300) @(posedge clk);        // runs to the end of the program and a while in the final loop
        #6.7 reset_n = 1'b0;                 // reset while in the final endless loop
        #11.0 reset_n = 1'b1;
        repeat (357) @(posedge clk);
        #0.4 reset_n = 1'b0;                 // reset shortly after a rising edge
        #31.3 reset_n = 1'b1;
        repeat (1500) @(posedge clk);
        #7.2 reset_n = 1'b0;
        #2.6 reset_n = 1'b1;                 // short reset pulse that covers no clock edge
        repeat (3300) @(posedge clk);
        $finish;
    end

    final begin
        if (err_readM)   $display("Hint: Output 'readM' has %0d mismatching samples.", err_readM);
        else             $display("Hint: Output 'readM' has no mismatches.");
        if (err_address) $display("Hint: Output 'address' has %0d mismatching samples.", err_address);
        else             $display("Hint: Output 'address' has no mismatches.");
        if (err_num)     $display("Hint: Output 'num_inst' has %0d mismatching samples.", err_num);
        else             $display("Hint: Output 'num_inst' has no mismatches.");
        if (err_port)    $display("Hint: Output 'output_port' has %0d mismatching samples.", err_port);
        else             $display("Hint: Output 'output_port' has no mismatches.");
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #5000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
