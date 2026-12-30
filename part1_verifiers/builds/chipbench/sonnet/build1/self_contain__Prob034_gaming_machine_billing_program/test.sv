`timescale 1ns/1ps
module tb;
  reg clk = 1'b0;
  always #5 clk = ~clk;
  reg rst_n = 1'b0;
  reg [9:0] money = 10'd0;
  reg set = 1'b0;
  reg boost = 1'b0;
  wire [9:0] remain_r, remain_d;
  wire yellow_r, yellow_d;
  wire red_r, red_d;

  // the value of red while reset is low (and until the first clock edge after it) is not specified
  reg rdone = 1'b0;
  always @(posedge clk or negedge rst_n) begin
    if (!rst_n) rdone <= 1'b0; else rdone <= 1'b1;
  end
  wire [11:0] CM = {10'h3FF, 1'b1, rdone};
  task charge(input [9:0] m);
    begin
      money = m; if (m > 10'd1023 - remain_r) money = 10'd1023 - remain_r;
      set = 1; cyc; set = 0;
    end
  endtask

  RefModule ref0 (.clk(clk), .rst_n(rst_n), .money(money), .set(set), .boost(boost), .remain(remain_r), .yellow(yellow_r), .red(red_r));
  TopModule dut (.clk(clk), .rst_n(rst_n), .money(money), .set(set), .boost(boost), .remain(remain_d), .yellow(yellow_d), .red(red_d));
  wire [11:0] rv = {remain_r, yellow_r, red_r};
  wire [11:0] dv = {remain_d, yellow_d, red_d};
  wire [11:0] cmask = CM;
  integer errors = 0, samples = 0;
  integer erra [0:0];
  integer ai_;
  initial for (ai_ = 0; ai_ < 0; ai_ = ai_ + 1) erra[ai_] = 0;
  reg chk_en = 1'b1;
  reg [11:0] rm, dm;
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

    integer i, r, p, pb;
    ncyc(3); rst_n = 1; ncyc(4);
    charge(10'd5); ncyc(8); boost = 1; charge(10'd7); ncyc(5); boost = 0; ncyc(3);
    charge(10'd12); ncyc(14); charge(10'd1); ncyc(3); boost = 1; ncyc(3); charge(10'd1); ncyc(3); boost = 0; ncyc(3);
    // set together with boost / while empty / large amounts
    boost = 1; money = 10'd9; set = 1; cyc; set = 0; ncyc(7);
    charge(10'd1000); ncyc(10); boost = 1; ncyc(10); boost = 0; charge(10'd1023); ncyc(3);
    for (i = 0; i < 6000; i = i + 1) begin
      if (i % 150 == 0) begin p = 3 + $urandom % 25; pb = 10 + $urandom % 80; end
      boost = (($urandom % 100) < pb);
      if (($urandom % 100) < p) begin
        case ($urandom % 5)
          0: charge($urandom % 4);
          1: charge($urandom % 12);
          2: charge($urandom % 40);
          3: charge($urandom);
          default: charge(1 + $urandom % 16);
        endcase
      end else cyc;
      r = $urandom % 500;
      if (r == 0) begin rst_n = 0; cyc; rst_n = 1; end
      else if (r == 1) begin rst_n = 0; #2; rst_n = 1; #1; end
      else if (r == 2) begin rst_n = 0; ncyc(2 + $urandom % 3); rst_n = 1; end
    end
    ncyc(3);
    $finish;
  end
  final begin
    $display("Simulation finished at %0t ns", $time);
    $display("Mismatches: %0d in %0d samples", best_err(0), samples);
  end
endmodule
