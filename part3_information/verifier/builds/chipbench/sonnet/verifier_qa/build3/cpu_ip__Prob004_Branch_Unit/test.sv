`timescale 1ns/1ps

// Combinational block: a free-running clock only times stimulus (1 ns after each rising edge) and
// sampling (+0.5, +2, +5.5, +9.5 ns after each rising edge).
module tb;
    reg clk = 1'b0;
    always #5 clk = ~clk;

    reg  [8:0]  Cur_PC;
    reg  [31:0] Imm;
    reg         JalrSel, Branch;
    reg  [31:0] AluResult;
    wire [31:0] PC_Imm_r, PC_Four_r, BrPC_r, PC_Imm_d, PC_Four_d, BrPC_d;
    wire        PcSel_r, PcSel_d;

    RefModule ref_i (.Cur_PC(Cur_PC), .Imm(Imm), .JalrSel(JalrSel), .Branch(Branch), .AluResult(AluResult),
                     .PC_Imm(PC_Imm_r), .PC_Four(PC_Four_r), .BrPC(BrPC_r), .PcSel(PcSel_r));
    TopModule dut_i (.Cur_PC(Cur_PC), .Imm(Imm), .JalrSel(JalrSel), .Branch(Branch), .AluResult(AluResult),
                     .PC_Imm(PC_Imm_d), .PC_Four(PC_Four_d), .BrPC(BrPC_d), .PcSel(PcSel_d));

    integer errors = 0, samples = 0, e_imm = 0, e_four = 0, e_br = 0, e_sel = 0;

    function automatic bit bad_bits(input logic [255:0] r, input logic [255:0] d, input int w);
        bad_bits = 1'b0;
        for (int i = 0; i < w; i++)
            if (r[i] !== 1'bx && r[i] !== d[i]) bad_bits = 1'b1;
    endfunction

    task automatic check;
        bit e;
        e = 1'b0;
        if (bad_bits(PC_Imm_r,  PC_Imm_d,  32)) begin e = 1; e_imm++;  end
        if (bad_bits(PC_Four_r, PC_Four_d, 32)) begin e = 1; e_four++; end
        if (bad_bits(BrPC_r,    BrPC_d,    32)) begin e = 1; e_br++;   end
        if (bad_bits(PcSel_r,   PcSel_d,   1))  begin e = 1; e_sel++;  end
        samples++;
        if (e) errors++;
    endtask

    always @(posedge clk) begin
        #0.5 check();
        #1.5 check();
        #3.5 check();
        #4.0 check();
    end

    // ---------------- stimulus ----------------
    task automatic apply(input [8:0] pc, input [31:0] imm, input jal, input br, input [31:0] alu);
        begin @(posedge clk); #1; Cur_PC = pc; Imm = imm; JalrSel = jal; Branch = br; AluResult = alu; end
    endtask

    integer seed, i, j, k;
    reg [31:0] r1, r2;
    reg [8:0]  pcs [0:7];
    reg [31:0] imms [0:7];
    initial begin
        seed = 32'hb2a9c;
        pcs[0] = 9'd0;   pcs[1] = 9'd1;   pcs[2] = 9'd4;   pcs[3] = 9'd255;
        pcs[4] = 9'd256; pcs[5] = 9'd508; pcs[6] = 9'd510; pcs[7] = 9'd511;
        imms[0] = 32'd0; imms[1] = 32'd4; imms[2] = 32'hFFFFFFFC; imms[3] = 32'hFFFFFFFF;
        imms[4] = 32'h7FFFFFFF; imms[5] = 32'h80000000; imms[6] = 32'hFFFFFE00; imms[7] = 32'h000001FC;
        Cur_PC = 0; Imm = 0; JalrSel = 0; Branch = 0; AluResult = 0;
        // exhaustive control combinations x AluResult[0] x corner pc/imm
        for (i = 0; i < 8; i = i + 1)
            for (j = 0; j < 8; j = j + 1)
                for (k = 0; k < 8; k = k + 1) begin
                    r1 = $random(seed);
                    apply(pcs[i], imms[j], k[2], k[1], {r1[31:1], k[0]});
                end
        // every PC value with all control combinations
        for (i = 0; i < 512; i = i + 1)
            for (k = 0; k < 8; k = k + 1) begin
                r1 = $random(seed); r2 = $random(seed);
                apply(i[8:0], r2, k[2], k[1], r1);
            end
        // random
        repeat (2500) begin
            r1 = $random(seed); r2 = $random(seed);
            apply($random(seed), r2, $random(seed), $random(seed), r1);
        end
        apply(9'd0, 32'd0, 1'b0, 1'b0, 32'd0);
        apply(9'd0, 32'd0, 1'b0, 1'b0, 32'd0);
        $finish;
    end

    final begin
        if (e_imm)  $display("Hint: Output 'PC_Imm' has %0d mismatching samples.", e_imm);   else $display("Hint: Output 'PC_Imm' has no mismatches.");
        if (e_four) $display("Hint: Output 'PC_Four' has %0d mismatching samples.", e_four); else $display("Hint: Output 'PC_Four' has no mismatches.");
        if (e_br)   $display("Hint: Output 'BrPC' has %0d mismatching samples.", e_br);      else $display("Hint: Output 'BrPC' has no mismatches.");
        if (e_sel)  $display("Hint: Output 'PcSel' has %0d mismatching samples.", e_sel);    else $display("Hint: Output 'PcSel' has no mismatches.");
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #10000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
