`timescale 1ns/1ps
module tb;
  reg clk = 1'b0;
  always #5 clk = ~clk;
  reg [8:0] Cur_PC = 9'd0;
  reg [31:0] Imm = 32'd0;
  reg JalrSel = 1'b0;
  reg Branch = 1'b0;
  reg [31:0] AluResult = 32'd0;
  wire [31:0] PC_Imm_r, PC_Imm_d;
  wire [31:0] PC_Four_r, PC_Four_d;
  wire [31:0] BrPC_r, BrPC_d;
  wire PcSel_r, PcSel_d;

  RefModule ref0 (.Cur_PC(Cur_PC), .Imm(Imm), .JalrSel(JalrSel), .Branch(Branch), .AluResult(AluResult), .PC_Imm(PC_Imm_r), .PC_Four(PC_Four_r), .BrPC(BrPC_r), .PcSel(PcSel_r));
  TopModule dut (.Cur_PC(Cur_PC), .Imm(Imm), .JalrSel(JalrSel), .Branch(Branch), .AluResult(AluResult), .PC_Imm(PC_Imm_d), .PC_Four(PC_Four_d), .BrPC(BrPC_d), .PcSel(PcSel_d));
  wire [96:0] rv = {PC_Imm_r, PC_Four_r, BrPC_r, PcSel_r};
  wire [96:0] dv = {PC_Imm_d, PC_Four_d, BrPC_d, PcSel_d};
  wire [96:0] cmask = {97{1'b1}};
  integer errors = 0, samples = 0;
  integer erra [0:0];
  integer ai_;
  initial for (ai_ = 0; ai_ < 0; ai_ = ai_ + 1) erra[ai_] = 0;
  reg chk_en = 1'b1;
  reg [96:0] rm, dm;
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

    integer i;
    // all 4 combos of (JalrSel, Branch) x AluResult[0]
    for (i = 0; i < 64; i = i + 1) begin
      Cur_PC = $urandom; Imm = $urandom; AluResult = $urandom;
      JalrSel = i[0]; Branch = i[1]; AluResult[0] = i[2];
      cyc;
    end
    for (i = 0; i < 4000; i = i + 1) begin
      Cur_PC = $urandom; Imm = $urandom; AluResult = $urandom; JalrSel = $urandom; Branch = $urandom;
      case ($urandom % 8)
        0: Imm = 32'hFFFFFFFC; 1: Imm = 32'h7FFFFFFF; 2: Imm = 32'h80000000;
        3: Imm = $urandom % 16; 4: Imm = -($urandom % 600); 5: Cur_PC = 9'h1FF;
        default: ;
      endcase
      cyc;
    end
    Cur_PC = 9'h1FF; Imm = 32'd1; AluResult = 32'hFFFFFFFF; JalrSel = 0; Branch = 1; cyc;
    Cur_PC = 9'h1FF; Imm = 32'd1; AluResult = 32'hFFFFFFFE; JalrSel = 0; Branch = 1; cyc;
    ncyc(3);
    $finish;
  end
  final begin
    $display("Simulation finished at %0t ns", $time);
    $display("Mismatches: %0d in %0d samples", best_err(0), samples);
  end
endmodule
