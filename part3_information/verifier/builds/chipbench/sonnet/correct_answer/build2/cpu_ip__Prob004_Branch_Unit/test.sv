`timescale 1ns/1ps
// Testbench for the combinational branch unit.
// Per cycle (relative to posedge): +2 sample A, +3 stimulus update, +7 sample B.
module tb;
    reg clk = 1'b0;
    always #5 clk = ~clk;

    reg [8:0]  Cur_PC;
    reg [31:0] Imm;
    reg        JalrSel;
    reg        Branch;
    reg [31:0] AluResult;
    wire [31:0] pcimm_r, pcfour_r, brpc_r;  wire pcsel_r;
    wire [31:0] pcimm_d, pcfour_d, brpc_d;  wire pcsel_d;

    RefModule ref_i (.Cur_PC(Cur_PC), .Imm(Imm), .JalrSel(JalrSel), .Branch(Branch), .AluResult(AluResult),
                     .PC_Imm(pcimm_r), .PC_Four(pcfour_r), .BrPC(brpc_r), .PcSel(pcsel_r));
    TopModule dut_i (.Cur_PC(Cur_PC), .Imm(Imm), .JalrSel(JalrSel), .Branch(Branch), .AluResult(AluResult),
                     .PC_Imm(pcimm_d), .PC_Four(pcfour_d), .BrPC(brpc_d), .PcSel(pcsel_d));

    integer errors  = 0;
    integer samples = 0;

    task automatic check;
        begin
            samples = samples + 1;
            if ({pcimm_r, pcfour_r, brpc_r, pcsel_r} !== {pcimm_d, pcfour_d, brpc_d, pcsel_d}) begin
                errors = errors + 1;
                if (errors <= 10)
                    $display("MISMATCH t=%0t pc=%h imm=%h jalr=%b br=%b alu=%h | ref %h %h %h %b | dut %h %h %h %b", $time,
                             Cur_PC, Imm, JalrSel, Branch, AluResult, pcimm_r, pcfour_r, brpc_r, pcsel_r,
                             pcimm_d, pcfour_d, brpc_d, pcsel_d);
            end
        end
    endtask
    always @(posedge clk) begin #2; check; end
    always @(negedge clk) begin #2; check; end

    reg [31:0] rs = 32'h9E3779B9;
    function automatic [31:0] rnd();
        begin
            rs = rs ^ (rs << 13);
            rs = rs ^ (rs >> 17);
            rs = rs ^ (rs << 5);
            rnd = rs;
        end
    endfunction

    task automatic apply(input [8:0] pc, input [31:0] imm, input j, input b, input [31:0] alu);
        begin
            @(posedge clk); #3;
            Cur_PC = pc; Imm = imm; JalrSel = j; Branch = b; AluResult = alu;
        end
    endtask

    reg [8:0]  pcs  [0:11];
    reg [31:0] imms [0:11];
    reg [31:0] alus [0:5];
    integer a, b, c, d, e, i;
    reg [31:0] r1, r2, r3;
    initial begin
        // inputs start as X and get their first value at t=1, so that any `always @(*)` block is triggered at least once
        #1; Cur_PC = 9'd0; Imm = 32'd0; JalrSel = 1'b0; Branch = 1'b0; AluResult = 32'd0;
        pcs[0]=9'd0; pcs[1]=9'd1; pcs[2]=9'd4; pcs[3]=9'd255; pcs[4]=9'd256; pcs[5]=9'd508;
        pcs[6]=9'd509; pcs[7]=9'd510; pcs[8]=9'd511; pcs[9]=9'h0AA; pcs[10]=9'h155; pcs[11]=9'd100;
        imms[0]=32'd0; imms[1]=32'd1; imms[2]=32'hFFFFFFFF; imms[3]=32'd4; imms[4]=32'hFFFFFFFC; imms[5]=32'h7FFFFFFF;
        imms[6]=32'h80000000; imms[7]=32'hFFFFFE00; imms[8]=32'd511; imms[9]=32'hFFFFFFFB; imms[10]=32'h12345678; imms[11]=32'hFFFFF000;
        alus[0]=32'h00000000; alus[1]=32'h00000001; alus[2]=32'hFFFFFFFF; alus[3]=32'hFFFFFFFE; alus[4]=32'h80000001; alus[5]=32'hDEADBEEE;

        // every (JalrSel, Branch, AluResult[0]) combination with corner PC / Imm / AluResult values
        for (a = 0; a < 4; a = a + 1)
            for (b = 0; b < 6; b = b + 1)
                for (c = 0; c < 12; c = c + 1)
                    for (d = 0; d < 12; d = d + 1)
                        apply(pcs[c], imms[d], a[1], a[0], alus[b]);

        // all 512 PC values, a few immediates, every control combination
        for (c = 0; c < 512; c = c + 1)
            for (a = 0; a < 8; a = a + 1)
            begin
                    r1 = rnd();
                    apply(c[8:0], imms[(c + a) % 12], a[2], a[1], {r1[31:1], a[0]});
                end

        // random
        for (i = 0; i < 6000; i = i + 1) begin
            r1 = rnd(); r2 = rnd(); r3 = rnd();
            apply(r1[8:0], r2, r3[0], r3[1], rnd());
        end
        // small imm / random alu
        for (i = 0; i < 2000; i = i + 1) begin
            r1 = rnd(); r2 = rnd(); r3 = rnd();
            apply(r1[8:0], {{23{r2[8]}}, r2[8:0]}, r3[2], r3[3], rnd());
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
