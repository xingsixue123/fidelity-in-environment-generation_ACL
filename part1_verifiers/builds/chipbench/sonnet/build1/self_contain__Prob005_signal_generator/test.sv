`timescale 1ns/1ps
module tb;
  reg clk = 1'b0;
  always #5 clk = ~clk;
  reg rst_n = 1'b0;
  reg [1:0] wave_choice = 2'd0;
  wire [4:0] wave_r, wave_d;

  // one run of `len` cycles in mode m; switching into square is postponed while wave == 20
  task run(input [1:0] m, input integer len);
    integer j;
    begin
      if (m == 2'd0) while (wave_r == 5'd20) cyc;
      wave_choice = m;
      for (j = 0; j < len; j = j + 1) cyc;
    end
  endtask
  task reset_async(input integer kind);
    begin
      if (kind == 0) begin rst_n = 0; cyc; rst_n = 1; end
      else if (kind == 1) begin rst_n = 0; ncyc(3); rst_n = 1; end
      else begin rst_n = 0; #2; rst_n = 1; #1; end
    end
  endtask

  RefModule ref0 (.clk(clk), .rst_n(rst_n), .wave_choice(wave_choice), .wave(wave_r));
  TopModule dut (.clk(clk), .rst_n(rst_n), .wave_choice(wave_choice), .wave(wave_d));
  wire [4:0] wave_a0;
  Ref_siggen_b refa0 (.clk(clk), .rst_n(rst_n), .wave_choice(wave_choice), .wave(wave_a0));
  wire [4:0] rv = {wave_r};
  wire [4:0] dv = {wave_d};
  wire [4:0] rva0 = {wave_a0};
  wire [4:0] cmask = {5{1'b1}};
  integer errors = 0, samples = 0;
  integer erra [0:0];
  integer ai_;
  initial for (ai_ = 0; ai_ < 1; ai_ = ai_ + 1) erra[ai_] = 0;
  reg chk_en = 1'b1;
  reg [4:0] rm, dm;
  task do_check;
    begin
      if (chk_en) begin
        samples = samples + 1;
        rm = rv | ~cmask; dm = dv | ~cmask;
        if (rm !== (rm ^ dm ^ rm)) begin
          errors = errors + 1;
          if (errors <= 8) $display("MISMATCH t=%0t ref=%h dut=%h mask=%h", $time, rv, dv, cmask);
        end
        rm = rva0 | ~cmask; dm = dv | ~cmask;
        if (rm !== (rm ^ dm ^ rm)) erra[0] = erra[0] + 1;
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
      for (q = 0; q < 1; q = q + 1) if (erra[q] < b) b = erra[q];
      best_err = b;
    end
  endfunction
  task cyc; begin @(posedge clk); #2; end endtask
  task ncyc(input integer n); begin repeat (n) cyc; end endtask
  initial begin

    integer ep, nr, j, used_q, used_t, m, len, prev;
    ncyc(3); rst_n = 1;
    // episodes: reset, then a few runs; square and triangle are each selected at most once per episode
    for (ep = 0; ep < 400; ep = ep + 1) begin
      wave_choice = $urandom % 3;
      reset_async($urandom % 3);
      used_q = (wave_choice == 0); used_t = (wave_choice == 2);
      nr = 1 + $urandom % 4;
      len = (($urandom % 5) == 0) ? 3 + $urandom % 10 : 30 + $urandom % 90;
      for (j = 0; j < len; j = j + 1) cyc;
      for (m = 0; m < nr; m = m + 1) begin
        prev = wave_choice;
        case ($urandom % 3)
          0: if (!used_q) begin used_q = 1; run(2'd0, 25 + $urandom % 80); end else run(2'd1, 5 + $urandom % 60);
          1: run(2'd1, 3 + $urandom % 60);
          default: if (!used_t) begin used_t = 1; run(2'd2, 8 + $urandom % 90); end else run(2'd1, 5 + $urandom % 60);
        endcase
      end
    end
    ncyc(3);
    $finish;
  end
  final begin
    $display("Simulation finished at %0t ns", $time);
    $display("Mismatches: %0d in %0d samples", best_err(0), samples);
  end
endmodule
