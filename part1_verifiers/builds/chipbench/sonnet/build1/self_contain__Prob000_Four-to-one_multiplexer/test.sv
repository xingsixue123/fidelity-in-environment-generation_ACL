`timescale 1ns/1ps
module tb;
  reg clk = 1'b0;
  always #5 clk = ~clk;
  reg [1:0] d0 = 2'b11;
  reg [1:0] d1 = 2'b10;
  reg [1:0] d2 = 2'b01;
  reg [1:0] d3 = 2'b00;
  reg [1:0] sel = 2'd0;
  wire [1:0] mux_out_r, mux_out_d;

  RefModule ref0 (.d0(d0), .d1(d1), .d2(d2), .d3(d3), .sel(sel), .mux_out(mux_out_r));
  TopModule dut (.d0(d0), .d1(d1), .d2(d2), .d3(d3), .sel(sel), .mux_out(mux_out_d));
  wire [1:0] rv = {mux_out_r};
  wire [1:0] dv = {mux_out_d};
  wire [1:0] cmask = {2{1'b1}};
  integer errors = 0, samples = 0;
  integer erra [0:0];
  integer ai_;
  initial for (ai_ = 0; ai_ < 0; ai_ = ai_ + 1) erra[ai_] = 0;
  reg chk_en = 1'b1;
  reg [1:0] rm, dm;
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
    // the given values, sweeping sel
    for (i = 0; i < 8; i = i + 1) begin sel = i[1:0]; cyc; end
    for (i = 0; i < 256; i = i + 1) begin {d3, d2, d1, d0} = i[7:0]; sel = 0; cyc; sel = 1; cyc; sel = 2; cyc; sel = 3; cyc; end
    for (i = 0; i < 100; i = i + 1) begin {d3, d2, d1, d0, sel} = $urandom; cyc; end
    ncyc(3);
    $finish;
  end
  final begin
    $display("Simulation finished at %0t ns", $time);
    $display("Mismatches: %0d in %0d samples", best_err(0), samples);
  end
endmodule
