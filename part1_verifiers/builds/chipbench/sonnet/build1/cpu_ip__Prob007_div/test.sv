`timescale 1ns/1ps
module tb;
  reg clk = 1'b0;
  always #5 clk = ~clk;
  reg rst = 1'b1;
  reg signed_div_i = 1'b0;
  reg [31:0] opdata1_i = 32'd0;
  reg [31:0] opdata2_i = 32'd0;
  reg start_i = 1'b0;
  reg annul_i = 1'b0;
  wire [63:0] result_o_r, result_o_d;
  wire ready_o_r, ready_o_d;

  function [31:0] rop;
    input integer dummy;
    integer r;
    begin
      r = $urandom % 12;
      case (r)
        0: rop = 32'h0;
        1: rop = 32'h1;
        2: rop = 32'hFFFFFFFF;
        3: rop = 32'h80000000;
        4: rop = 32'h7FFFFFFF;
        5: rop = $urandom % 16;
        6: rop = $urandom % 65536;
        7: rop = -($urandom % 100);
        8: rop = $urandom >> ($urandom % 32);
        default: rop = $urandom;
      endcase
    end
  endfunction
  // mode 0: normal (hold start `hold` extra cycles after ready, then drop)
  // mode 1: drop start so that start_i=0 on the edge where the result would appear (result discarded)
  // mode 2: annul pulse on the k-th edge after the start edge (dropstart: also drop start)
  // mode 3: synchronous reset pulse on the k-th edge after the start edge (dropstart: also drop start)
  // mode 4: operands/sign change before the k-th edge after the start edge
  task do_div(input [31:0] a, input [31:0] b, input s, input integer mode, input integer k, input integer hold, input integer gap, input integer dropstart);
    integer lat;
    begin
      lat = (b == 32'd0) ? 2 : 34;
      opdata1_i = a; opdata2_i = b; signed_div_i = s; start_i = 1'b1; annul_i = 1'b0;
      cyc;                                   // edge S: start sampled
      case (mode)
        0: begin
             repeat (lat) cyc;               // ready has risen
             repeat (hold) cyc;
             start_i = 1'b0; cyc;
           end
        1: begin
             repeat (lat - 1) cyc;
             start_i = 1'b0; cyc;            // edge S+lat samples start=0
             cyc;
           end
        2: begin
             repeat (k - 1) cyc;
             annul_i = 1'b1; if (dropstart) start_i = 1'b0;
             cyc;                            // edge S+k : annul
             annul_i = 1'b0;
             if (!dropstart) begin
               cyc;                          // edge S+k+1 : restart (start still 1)
               repeat (lat) cyc;
               repeat (hold) cyc;
               start_i = 1'b0; cyc;
             end else begin
               repeat (3) cyc;
             end
           end
        3: begin
             repeat (k - 1) cyc;
             rst = 1'b1; if (dropstart) start_i = 1'b0;
             cyc;
             rst = 1'b0;
             if (!dropstart) begin
               cyc;
               repeat (lat) cyc;
               repeat (hold) cyc;
               start_i = 1'b0; cyc;
             end else begin
               repeat (3) cyc;
             end
           end
        4: begin
             repeat (k - 1) cyc;
             opdata1_i = rop(0); opdata2_i = rop(0); signed_div_i = $urandom;
             if (opdata2_i == 32'd0) opdata2_i = 32'd3;
             repeat (lat - k) cyc;
             repeat (hold) cyc;
             start_i = 1'b0; cyc;
           end
      endcase
      start_i = 1'b0; annul_i = 1'b0; rst = 1'b0;
      repeat (gap) begin
        if (($urandom % 3) == 0) annul_i = 1'b1; else annul_i = 1'b0;
        if (($urandom % 4) == 0) signed_div_i = ~signed_div_i;
        cyc;
      end
      annul_i = 1'b0;
    end
  endtask

  RefModule ref0 (.clk(clk), .rst(rst), .signed_div_i(signed_div_i), .opdata1_i(opdata1_i), .opdata2_i(opdata2_i), .start_i(start_i), .annul_i(annul_i), .result_o(result_o_r), .ready_o(ready_o_r));
  TopModule dut (.clk(clk), .rst(rst), .signed_div_i(signed_div_i), .opdata1_i(opdata1_i), .opdata2_i(opdata2_i), .start_i(start_i), .annul_i(annul_i), .result_o(result_o_d), .ready_o(ready_o_d));
  wire [64:0] rv = {result_o_r, ready_o_r};
  wire [64:0] dv = {result_o_d, ready_o_d};
  wire [64:0] cmask = {65{1'b1}};
  integer errors = 0, samples = 0;
  integer erra [0:0];
  integer ai_;
  initial for (ai_ = 0; ai_ < 0; ai_ = ai_ + 1) erra[ai_] = 0;
  reg chk_en = 1'b1;
  reg [64:0] rm, dm;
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

    integer i, md, r;
    reg [31:0] a, b;
    reg s;
    rst = 1; ncyc(3); rst = 0; ncyc(2);
    // directed cases (normal mode)
    do_div(32'd100, 32'd7, 0, 0, 0, 1, 0, 0);
    do_div(32'd100, 32'd7, 1, 0, 0, 2, 1, 0);
    do_div(-32'd100, 32'd7, 1, 0, 0, 0, 0, 0);
    do_div(32'd100, -32'd7, 1, 0, 0, 0, 0, 0);
    do_div(-32'd100, -32'd7, 1, 0, 0, 3, 2, 0);
    do_div(-32'd100, -32'd7, 0, 0, 0, 0, 0, 0);
    do_div(32'h80000000, 32'hFFFFFFFF, 1, 0, 0, 0, 0, 0);
    do_div(32'h80000000, 32'hFFFFFFFF, 0, 0, 0, 0, 0, 0);
    do_div(32'h80000000, 32'h80000000, 1, 0, 0, 0, 0, 0);
    do_div(32'h7FFFFFFF, 32'h80000000, 1, 0, 0, 0, 0, 0);
    do_div(32'hFFFFFFFF, 32'hFFFFFFFF, 1, 0, 0, 0, 0, 0);
    do_div(32'hFFFFFFFF, 32'h1, 1, 0, 0, 0, 0, 0);
    do_div(32'hFFFFFFFF, 32'h2, 0, 0, 0, 0, 0, 0);
    do_div(32'd0, 32'd5, 1, 0, 0, 0, 0, 0);
    do_div(32'd5, 32'd0, 0, 0, 0, 1, 0, 0);
    do_div(32'd5, 32'd0, 1, 0, 0, 0, 1, 0);
    do_div(-32'd5, 32'd0, 1, 0, 0, 3, 0, 0);
    do_div(32'd5, 32'd0, 1, 1, 0, 0, 1, 0);       // by zero, start dropped at the result edge
    do_div(32'd1234567, 32'd89, 1, 1, 0, 0, 2, 0); // discarded
    do_div(32'd1234567, 32'd89, 0, 1, 0, 0, 0, 0);
    do_div(32'd1234567, 32'd89, 0, 0, 0, 1, 3, 0);
    // random
    for (i = 0; i < 520; i = i + 1) begin
      a = rop(0); b = rop(0); s = $urandom;
      r = $urandom % 100;
      if (r < 52) md = 0; else if (r < 62) md = 1; else if (r < 72) md = 2; else if (r < 80) md = 3; else md = 4;
      if (b == 32'd0 && (md == 2 || md == 3 || md == 4)) md = 0;
      case (md)
        0: do_div(a, b, s, 0, 0, $urandom % 4, $urandom % 4, 0);
        1: do_div(a, b, s, 1, 0, 0, $urandom % 4, 0);
        2: do_div(a, b, s, 2, 1 + ($urandom % 32), $urandom % 3, $urandom % 4, $urandom % 2);
        3: do_div(a, b, s, 3, 1 + ($urandom % 33), $urandom % 3, $urandom % 4, $urandom % 2);
        default: do_div(a, b, s, 4, 2 + ($urandom % 32), $urandom % 3, $urandom % 4, 0);
      endcase
    end
    // operand changes right around the final edge (S+33) to pin which edge the sign is taken from
    for (i = 0; i < 40; i = i + 1) begin
      a = rop(0) | 32'h80000000 * ($urandom % 2); b = rop(0); if (b == 0) b = 5; s = 1;
      do_div(a, b, s, 4, 30 + ($urandom % 5), 0, 1, 0);
    end
    ncyc(5);
    ncyc(3);
    $finish;
  end
  final begin
    $display("Simulation finished at %0t ns", $time);
    $display("Mismatches: %0d in %0d samples", best_err(0), samples);
  end
endmodule
