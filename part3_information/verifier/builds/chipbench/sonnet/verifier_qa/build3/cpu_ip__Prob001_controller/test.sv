`timescale 1ns/1ps

// Combinational block: a free-running clock is only used to time stimulus (1 ns after each rising edge)
// and sampling (+0.5, +2, +5.5, +9.5 ns after each rising edge).
module tb;
    reg clk = 1'b0;
    always #5 clk = ~clk;

    reg  [6:0] Opcode;
    wire       ALUSrc_r, MemtoReg_r, RegWrite_r, MemRead_r, MemWrite_r, Branch_r, JalrSel_r;
    wire [1:0] ALUOp_r, RWSel_r;
    wire       ALUSrc_d, MemtoReg_d, RegWrite_d, MemRead_d, MemWrite_d, Branch_d, JalrSel_d;
    wire [1:0] ALUOp_d, RWSel_d;

    RefModule ref_i (.Opcode(Opcode), .ALUSrc(ALUSrc_r), .MemtoReg(MemtoReg_r), .RegWrite(RegWrite_r),
                     .MemRead(MemRead_r), .MemWrite(MemWrite_r), .ALUOp(ALUOp_r), .Branch(Branch_r),
                     .JalrSel(JalrSel_r), .RWSel(RWSel_r));
    TopModule dut_i (.Opcode(Opcode), .ALUSrc(ALUSrc_d), .MemtoReg(MemtoReg_d), .RegWrite(RegWrite_d),
                     .MemRead(MemRead_d), .MemWrite(MemWrite_d), .ALUOp(ALUOp_d), .Branch(Branch_d),
                     .JalrSel(JalrSel_d), .RWSel(RWSel_d));

    integer errors = 0, samples = 0;
    integer e_alusrc = 0, e_m2r = 0, e_rw = 0, e_mr = 0, e_mw = 0, e_aluop = 0, e_br = 0, e_jalr = 0, e_rwsel = 0;

    function automatic bit bad_bits(input logic [255:0] r, input logic [255:0] d, input int w);
        bad_bits = 1'b0;
        for (int i = 0; i < w; i++)
            if (r[i] !== 1'bx && r[i] !== d[i]) bad_bits = 1'b1;
    endfunction

    task automatic check;
        bit e;
        e = 1'b0;
        if (bad_bits(ALUSrc_r,   ALUSrc_d,   1)) begin e = 1; e_alusrc++; end
        if (bad_bits(MemtoReg_r, MemtoReg_d, 1)) begin e = 1; e_m2r++;    end
        if (bad_bits(RegWrite_r, RegWrite_d, 1)) begin e = 1; e_rw++;     end
        if (bad_bits(MemRead_r,  MemRead_d,  1)) begin e = 1; e_mr++;     end
        if (bad_bits(MemWrite_r, MemWrite_d, 1)) begin e = 1; e_mw++;     end
        if (bad_bits(ALUOp_r,    ALUOp_d,    2)) begin e = 1; e_aluop++;  end
        if (bad_bits(Branch_r,   Branch_d,   1)) begin e = 1; e_br++;     end
        if (bad_bits(JalrSel_r,  JalrSel_d,  1)) begin e = 1; e_jalr++;   end
        if (bad_bits(RWSel_r,    RWSel_d,    2)) begin e = 1; e_rwsel++;  end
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
    task automatic step(input [6:0] op);
        begin @(posedge clk); #1; Opcode = op; end
    endtask

    integer i, seed;
    initial begin
        seed = 32'h1c0de;
        Opcode = 7'b0110011;
        // all 128 opcodes ascending, descending
        for (i = 0; i < 128; i = i + 1) step(i[6:0]);
        for (i = 127; i >= 0; i = i - 1) step(i[6:0]);
        // the nine valid classes interleaved with invalid neighbours (single-bit flips of each valid opcode)
        for (i = 0; i < 9; i = i + 1) begin
            case (i)
                0: step(7'b0110011); 1: step(7'b0010011); 2: step(7'b0000011);
                3: step(7'b0100011); 4: step(7'b1100011); 5: step(7'b1101111);
                6: step(7'b1100111); 7: step(7'b0110111); 8: step(7'b0010111);
            endcase
            step(7'b0000000); step(7'b1111111);
        end
        // random opcodes, biased toward the valid ones half the time
        repeat (3000) begin
            case ($random(seed) & 15)
                0: step(7'b0110011); 1: step(7'b0010011); 2: step(7'b0000011);
                3: step(7'b0100011); 4: step(7'b1100011); 5: step(7'b1101111);
                6: step(7'b1100111); 7: step(7'b0110111); 8: step(7'b0010111);
                default: step($random(seed));
            endcase
        end
        step(7'b0110011);
        step(7'b0110011);
        $finish;
    end

    final begin
        if (e_alusrc) $display("Hint: Output 'ALUSrc' has %0d mismatching samples.", e_alusrc); else $display("Hint: Output 'ALUSrc' has no mismatches.");
        if (e_m2r)    $display("Hint: Output 'MemtoReg' has %0d mismatching samples.", e_m2r);   else $display("Hint: Output 'MemtoReg' has no mismatches.");
        if (e_rw)     $display("Hint: Output 'RegWrite' has %0d mismatching samples.", e_rw);    else $display("Hint: Output 'RegWrite' has no mismatches.");
        if (e_mr)     $display("Hint: Output 'MemRead' has %0d mismatching samples.", e_mr);     else $display("Hint: Output 'MemRead' has no mismatches.");
        if (e_mw)     $display("Hint: Output 'MemWrite' has %0d mismatching samples.", e_mw);    else $display("Hint: Output 'MemWrite' has no mismatches.");
        if (e_aluop)  $display("Hint: Output 'ALUOp' has %0d mismatching samples.", e_aluop);    else $display("Hint: Output 'ALUOp' has no mismatches.");
        if (e_br)     $display("Hint: Output 'Branch' has %0d mismatching samples.", e_br);      else $display("Hint: Output 'Branch' has no mismatches.");
        if (e_jalr)   $display("Hint: Output 'JalrSel' has %0d mismatching samples.", e_jalr);   else $display("Hint: Output 'JalrSel' has no mismatches.");
        if (e_rwsel)  $display("Hint: Output 'RWSel' has %0d mismatching samples.", e_rwsel);    else $display("Hint: Output 'RWSel' has no mismatches.");
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #1000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
