`timescale 1ns/1ps
// Testbench for the RISC-V controller. All 128 opcode values are applied (several times, in different orders).
// Comparison masks:
//  * listed opcodes (R, I, LW, SW, BR, JAL, JALR, LUI, AUIPC): all outputs compared, except the don't-care ones:
//      - MemtoReg is only meaningful when the register write-back source is RWSel=00 and RegWrite=1,
//      - RWSel is only meaningful when RegWrite=1.
//  * any other opcode: the prompt only states ALUSrc=0 ("0 for every other opcode"); everything else is masked.
// Per cycle (relative to posedge): +2 sample A, +3 stimulus update, +7 sample B.
module tb;
    reg clk = 1'b0;
    always #5 clk = ~clk;

    reg [6:0] Opcode;
    wire a_r, m2r_r, rw_r, mr_r, mw_r, br_r, jr_r;  wire [1:0] aop_r, rws_r;
    wire a_d, m2r_d, rw_d, mr_d, mw_d, br_d, jr_d;  wire [1:0] aop_d, rws_d;

    RefModule ref_i (.Opcode(Opcode), .ALUSrc(a_r), .MemtoReg(m2r_r), .RegWrite(rw_r), .MemRead(mr_r), .MemWrite(mw_r),
                     .ALUOp(aop_r), .Branch(br_r), .JalrSel(jr_r), .RWSel(rws_r));
    TopModule dut_i (.Opcode(Opcode), .ALUSrc(a_d), .MemtoReg(m2r_d), .RegWrite(rw_d), .MemRead(mr_d), .MemWrite(mw_d),
                     .ALUOp(aop_d), .Branch(br_d), .JalrSel(jr_d), .RWSel(rws_d));

    wire [10:0] vec_r = {a_r, m2r_r, rw_r, mr_r, mw_r, aop_r, br_r, jr_r, rws_r};
    wire [10:0] vec_d = {a_d, m2r_d, rw_d, mr_d, mw_d, aop_d, br_d, jr_d, rws_d};

    function automatic known_op(input [6:0] op);
        known_op = (op == 7'b0110011) || (op == 7'b0010011) || (op == 7'b0000011) || (op == 7'b0100011) ||
                   (op == 7'b1100011) || (op == 7'b1101111) || (op == 7'b1100111) || (op == 7'b0110111) ||
                   (op == 7'b0010111);
    endfunction

    reg [10:0] mask;
    always @* begin
        mask = 11'b0;
        if (known_op(Opcode)) begin
            mask = 11'b11111_11_1_1_11;
            if (!rw_r || rws_r != 2'b00) mask[9] = 1'b0;     // MemtoReg don't care
            if (!rw_r)                   mask[1:0] = 2'b00;  // RWSel don't care
        end else begin
            mask[10] = 1'b1;                                  // ALUSrc only
        end
    end

    integer errors  = 0;
    integer samples = 0;
    reg [10:0] mr, md;

    task automatic check;
        begin
            samples = samples + 1;
            mr = vec_r & mask; md = vec_d & mask;
            if (mr !== md) begin
                errors = errors + 1;
                if (errors <= 10)
                    $display("MISMATCH t=%0t op=%b ref={ALUSrc,M2R,RegW,MemR,MemW,ALUOp,Br,Jalr,RWSel}=%b dut=%b mask=%b", $time, Opcode, vec_r, vec_d, mask);
            end
        end
    endtask
    always @(posedge clk) begin #2; check; end
    always @(negedge clk) begin #2; check; end

    task automatic apply(input [6:0] op);
        begin
            @(posedge clk); #3;
            Opcode = op;
        end
    endtask

    integer i, k;
    reg [31:0] rs = 32'hBB67AE85;
    reg [6:0] lst [0:8];
    initial begin
        // inputs start as X and get their first value at t=1, so that any `always @(*)` block is triggered at least once
        #1; Opcode = 7'd0;
        lst[0]=7'b0110011; lst[1]=7'b0010011; lst[2]=7'b0000011; lst[3]=7'b0100011; lst[4]=7'b1100011;
        lst[5]=7'b1101111; lst[6]=7'b1100111; lst[7]=7'b0110111; lst[8]=7'b0010111;
        for (i = 0; i < 128; i = i + 1) apply(i[6:0]);
        for (i = 127; i >= 0; i = i - 1) apply(i[6:0]);
        // transitions between every ordered pair of listed instructions
        for (i = 0; i < 9; i = i + 1)
            for (k = 0; k < 9; k = k + 1) begin
                apply(lst[i]); apply(lst[k]);
            end
        // single-bit neighbours of the listed opcodes (must not be decoded as the listed instruction)
        for (i = 0; i < 9; i = i + 1)
            for (k = 0; k < 7; k = k + 1) begin
                apply(lst[i]); apply(lst[i] ^ (7'd1 << k));
            end
        for (i = 0; i < 2000; i = i + 1) begin
            rs = rs ^ (rs << 13); rs = rs ^ (rs >> 17); rs = rs ^ (rs << 5);
            apply(rs[6:0]);
        end
        @(posedge clk); #3;
        @(posedge clk); #3;
        $finish;
    end

    final begin
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end

    initial begin
        #50000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
