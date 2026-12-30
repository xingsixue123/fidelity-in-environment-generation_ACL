`timescale 1ns/1ps
module tb;
  reg clk = 0;
  always #5 clk = ~clk;

  reg [6:0] Opcode;   // X until the first apply() so every always @* sees a real change

  wire       r_ALUSrc, r_MemtoReg, r_RegWrite, r_MemRead, r_MemWrite, r_Branch, r_JalrSel;
  wire [1:0] r_ALUOp, r_RWSel;
  wire       d_ALUSrc, d_MemtoReg, d_RegWrite, d_MemRead, d_MemWrite, d_Branch, d_JalrSel;
  wire [1:0] d_ALUOp, d_RWSel;

  RefModule rm (.Opcode(Opcode), .ALUSrc(r_ALUSrc), .MemtoReg(r_MemtoReg), .RegWrite(r_RegWrite),
                .MemRead(r_MemRead), .MemWrite(r_MemWrite), .ALUOp(r_ALUOp), .Branch(r_Branch),
                .JalrSel(r_JalrSel), .RWSel(r_RWSel));
  TopModule dut (.Opcode(Opcode), .ALUSrc(d_ALUSrc), .MemtoReg(d_MemtoReg), .RegWrite(d_RegWrite),
                 .MemRead(d_MemRead), .MemWrite(d_MemWrite), .ALUOp(d_ALUOp), .Branch(d_Branch),
                 .JalrSel(d_JalrSel), .RWSel(d_RWSel));

  // vector bit order: [10]=ALUSrc [9]=MemtoReg [8]=RegWrite [7]=MemRead [6]=MemWrite
  //                   [5:4]=ALUOp [3]=Branch [2]=JalrSel [1:0]=RWSel
  wire [10:0] rv = {r_ALUSrc, r_MemtoReg, r_RegWrite, r_MemRead, r_MemWrite, r_ALUOp, r_Branch, r_JalrSel, r_RWSel};
  wire [10:0] dv = {d_ALUSrc, d_MemtoReg, d_RegWrite, d_MemRead, d_MemWrite, d_ALUOp, d_Branch, d_JalrSel, d_RWSel};

  // Which output bits the prompt determines for a given opcode (1 = compared).
  //  - undefined opcodes: only ALUSrc (=0) is specified
  //  - MemtoReg only matters when the write data comes from the register-write-back path (R, I, LW)
  //  - RWSel only matters for instructions that write a register
  //  - Branch for JALR is not pinned down (JalrSel decides there)
  function [10:0] care(input [6:0] op);
    reg [10:0] c;
    begin
      c = 11'h7FF;
      case (op)
        7'b0110011, 7'b0010011, 7'b0000011: c = 11'h7FF;
        7'b0100011, 7'b1100011:              begin c[9] = 1'b0; c[1:0] = 2'b00; end
        7'b1101111, 7'b0110111, 7'b0010111:  c[9] = 1'b0;
        7'b1100111:                          begin c[9] = 1'b0; c[3] = 1'b0; end
        default:                             c = 11'b100_0000_0000;
      endcase
      care = c;
    end
  endfunction

  integer errors = 0, samples = 0;
  reg chk_en = 0;

  task check;
    reg [10:0] m;
    begin
      if (chk_en) begin
        m = care(Opcode);
        samples = samples + 1;
        if (((rv ^ dv) & m) !== 11'b0) begin
          errors = errors + 1;
          if (errors <= 10)
            $display("ERR t=%0t Opcode=%b ref=%b dut=%b care=%b", $time, Opcode, rv, dv, m);
        end
      end
    end
  endtask

  always @(posedge clk) begin
    #4 check();
    #5 check();
  end

  task apply(input [6:0] op);
    begin
      @(posedge clk); #1;
      Opcode = op;
    end
  endtask

  integer i, j, k;
  reg [6:0] v;
  initial begin
    // all opcodes, ascending then descending
    for (i = 0; i < 128; i = i + 1) begin apply(i[6:0]); chk_en = 1; end
    for (i = 127; i >= 0; i = i - 1) apply(i[6:0]);
    // every ordered pair of opcodes back to back
    for (i = 0; i < 128; i = i + 1)
      for (j = 0; j < 128; j = j + 1) begin
        apply(i[6:0]);
        apply(j[6:0]);
      end
    // single-bit-away neighbours of the defined opcodes (catch partial decoding)
    for (i = 0; i < 9; i = i + 1) begin
      case (i)
        0: v = 7'b0110011; 1: v = 7'b0010011; 2: v = 7'b0000011; 3: v = 7'b0100011;
        4: v = 7'b1100011; 5: v = 7'b1101111; 6: v = 7'b1100111; 7: v = 7'b0110111;
        default: v = 7'b0010111;
      endcase
      for (k = 0; k < 7; k = k + 1) begin
        apply(v); apply(v ^ (7'd1 << k));
      end
    end
    // random
    for (i = 0; i < 20000; i = i + 1) begin
      if (($urandom & 3) == 0) begin
        case ($urandom % 9)
          0: v = 7'b0110011; 1: v = 7'b0010011; 2: v = 7'b0000011; 3: v = 7'b0100011;
          4: v = 7'b1100011; 5: v = 7'b1101111; 6: v = 7'b1100111; 7: v = 7'b0110111;
          default: v = 7'b0010111;
        endcase
        apply(v);
      end else apply($urandom);
    end
    apply(7'd0);
    @(posedge clk); #20;
    $finish;
  end

  final $display("Mismatches: %0d in %0d samples", errors, samples);

  initial begin
    #10000000;
    $display("TIMEOUT");
    $finish;
  end
endmodule
