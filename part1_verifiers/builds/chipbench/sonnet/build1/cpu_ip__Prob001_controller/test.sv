`timescale 1ns/1ps
module tb;
  reg clk = 1'b0;
  always #5 clk = ~clk;
  reg [6:0] Opcode = 7'd0;
  wire ALUSrc_r, ALUSrc_d;
  wire MemtoReg_r, MemtoReg_d;
  wire RegWrite_r, RegWrite_d;
  wire MemRead_r, MemRead_d;
  wire MemWrite_r, MemWrite_d;
  wire [1:0] ALUOp_r, ALUOp_d;
  wire Branch_r, Branch_d;
  wire JalrSel_r, JalrSel_d;
  wire [1:0] RWSel_r, RWSel_d;

  RefModule ref0 (.Opcode(Opcode), .ALUSrc(ALUSrc_r), .MemtoReg(MemtoReg_r), .RegWrite(RegWrite_r), .MemRead(MemRead_r), .MemWrite(MemWrite_r), .ALUOp(ALUOp_r), .Branch(Branch_r), .JalrSel(JalrSel_r), .RWSel(RWSel_r));
  TopModule dut (.Opcode(Opcode), .ALUSrc(ALUSrc_d), .MemtoReg(MemtoReg_d), .RegWrite(RegWrite_d), .MemRead(MemRead_d), .MemWrite(MemWrite_d), .ALUOp(ALUOp_d), .Branch(Branch_d), .JalrSel(JalrSel_d), .RWSel(RWSel_d));
  wire [10:0] rv = {ALUSrc_r, MemtoReg_r, RegWrite_r, MemRead_r, MemWrite_r, ALUOp_r, Branch_r, JalrSel_r, RWSel_r};
  wire [10:0] dv = {ALUSrc_d, MemtoReg_d, RegWrite_d, MemRead_d, MemWrite_d, ALUOp_d, Branch_d, JalrSel_d, RWSel_d};
  wire [10:0] cmask = (Opcode==7'b0110011||Opcode==7'b0010011||Opcode==7'b0000011||Opcode==7'b0100011||Opcode==7'b1100011||Opcode==7'b1101111||Opcode==7'b1100111||Opcode==7'b0110111||Opcode==7'b0010111) ? 12'hFFF : 12'b100000000000;
  integer errors = 0, samples = 0;
  integer erra [0:0];
  integer ai_;
  initial for (ai_ = 0; ai_ < 0; ai_ = ai_ + 1) erra[ai_] = 0;
  reg chk_en = 1'b1;
  reg [10:0] rm, dm;
  task do_check;
    begin
      if (chk_en) begin
        samples = samples + 1;
        rm = rv | ~cmask; dm = dv | ~cmask;
        if (rm !== (rm ^ dm ^ rm)) begin
          errors = errors + 1;
          if (errors <= 8) $display("MISMATCH t=%0t ref=%h dut=%h mask=%h", $time, rv, dv, cmask);
        end
      end
    end
  endtask
  always @(posedge clk) begin
    #1 do_check;
    #2 do_check;
    #3 do_check;
    #3 do_check;
  end
  function integer best_err(input integer dummy);
    integer b, q;
    begin
      b = errors;
      for (q = 0; q < 0; q = q + 1) if (erra[q] < b) b = erra[q];
      best_err = b;
    end
  endfunction
  task cyc; begin @(posedge clk); #2; end endtask
  task ncyc(input integer n); begin repeat (n) cyc; end endtask
  initial begin

    integer i, k;
    for (k = 0; k < 3; k = k + 1)
      for (i = 0; i < 128; i = i + 1) begin
        Opcode = (k == 1) ? (127 - i) : i; cyc;
      end
    // repeat the defined opcodes in random order
    for (i = 0; i < 200; i = i + 1) begin
      case ($urandom % 9)
        0: Opcode = 7'b0110011; 1: Opcode = 7'b0010011; 2: Opcode = 7'b0000011;
        3: Opcode = 7'b0100011; 4: Opcode = 7'b1100011; 5: Opcode = 7'b1101111;
        6: Opcode = 7'b1100111; 7: Opcode = 7'b0110111; default: Opcode = 7'b0010111;
      endcase
      cyc;
    end
    ncyc(3);
    $finish;
  end
  final begin
    $display("Simulation finished at %0t ns", $time);
    $display("Mismatches: %0d in %0d samples", best_err(0), samples);
  end
endmodule
