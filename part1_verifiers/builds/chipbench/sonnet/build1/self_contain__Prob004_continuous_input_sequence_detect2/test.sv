`timescale 1ns/1ps
module tb;
  reg clk = 1'b0;
  always #5 clk = ~clk;
  reg rst_n = 1'b0;
  reg data = 1'b0;
  reg data_valid = 1'b0;
  wire match_r, match_d;

  task sendv(input [3:0] v, input integer gapmode);
    integer j;
    begin
      for (j = 3; j >= 0; j = j - 1) begin
        // optional invalid cycles (with random data) in front of every bit
        if (gapmode != 0) while (($urandom % 3) == 0) begin data_valid = 0; data = $urandom; cyc; end
        data_valid = 1; data = v[j]; cyc;
      end
    end
  endtask

  RefModule ref0 (.clk(clk), .rst_n(rst_n), .data(data), .data_valid(data_valid), .match(match_r));
  TopModule dut (.clk(clk), .rst_n(rst_n), .data(data), .data_valid(data_valid), .match(match_d));
  wire [0:0] rv = {match_r};
  wire [0:0] dv = {match_d};
  reg rseen = 1'b0;
  always @(posedge clk) rseen <= (rst_n == 1'b0);
  wire rst_pend = (rst_n == 1'b0) && !rseen;
  wire [0:0] cmask = rst_pend ? 1'b0 : ({1{1'b1}});
  integer errors = 0, samples = 0;
  integer erra [0:0];
  integer ai_;
  initial for (ai_ = 0; ai_ < 0; ai_ = ai_ + 1) erra[ai_] = 0;
  reg chk_en = 1'b1;
  reg [0:0] rm, dm;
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

    integer i, r;
    reg [3:0] pat;
    ncyc(3); rst_n = 1; ncyc(2);
    sendv(4'b0110, 0); data_valid = 0; ncyc(3);
    sendv(4'b0110, 0); sendv(4'b0110, 0); data_valid = 0; ncyc(2);
    sendv(4'b0110, 1); sendv(4'b0110, 1); sendv(4'b0110, 1); data_valid = 0; ncyc(3);
    sendv(4'b0110, 0); sendv(4'b0, 0); sendv(4'b0110, 0); data_valid = 0; ncyc(2);           // 0110 then 0..., not overlapped
    // 0110110 : the second 0110 shares the last 0 and must NOT be counted as overlapped match start
    sendv(4'b0110, 0); data_valid = 1; data = 1; cyc; data = 1; cyc; data = 0; cyc; data_valid = 0; ncyc(3);
    // valid low in the match cycle -> restart
    sendv(4'b0110, 0); data_valid = 0; data = 1; ncyc(2); data_valid = 1; data = 1; cyc; data = 1; cyc; data = 0; cyc; data_valid = 0; ncyc(3);
    sendv(4'b0110, 0); data_valid = 0; data = 0; cyc; data_valid = 1; data = 1; cyc; data = 1; cyc; data = 0; cyc; data_valid = 0; ncyc(3);
    // 0110 with the valid bit low in the cycle of the match, followed by 110
    sendv(4'b0110, 0); data_valid = 0; cyc; sendv(4'b0110, 0); data_valid = 0; ncyc(3);
    // after a match, a new 0 starts a new sequence: 0110 0110
    sendv(4'b0110, 0); sendv(4'b0110, 0); data_valid = 0; ncyc(2);
    for (i = 0; i < 5000; i = i + 1) begin
      r = $urandom % 16;
      pat = 4'b0110;
      if (r < 6) sendv(pat, $urandom % 2);
      else if (r < 8) sendv(pat ^ (4'd1 << ($urandom % 4)), $urandom % 2);
      else if (r == 8) begin sendv(pat, 0); rst_n = 0; ncyc(1 + $urandom % 2); rst_n = 1; end
      else if (r == 9) begin sendv(pat & 4'b1110, 0); data_valid = 1; data = 0; rst_n = 0; ncyc(1 + $urandom % 2); rst_n = 1; end
      else begin data_valid = $urandom; data = $urandom; cyc; end
    end
    data_valid = 0;
    ncyc(3);
    $finish;
  end
  final begin
    $display("Simulation finished at %0t ns", $time);
    $display("Mismatches: %0d in %0d samples", best_err(0), samples);
  end
endmodule
