`timescale 1ns/1ps
module tb;
  reg clk = 1'b0;
  always #5 clk = ~clk;
  reg rst_n = 1'b0;
  reg valid_a = 1'b0;
  reg data_a = 1'b0;
  wire ready_a_r, ready_a_d;
  wire valid_b_r, valid_b_d;
  wire [5:0] data_b_r, data_b_d;

  RefModule ref0 (.clk(clk), .rst_n(rst_n), .valid_a(valid_a), .data_a(data_a), .ready_a(ready_a_r), .valid_b(valid_b_r), .data_b(data_b_r));
  TopModule dut (.clk(clk), .rst_n(rst_n), .valid_a(valid_a), .data_a(data_a), .ready_a(ready_a_d), .valid_b(valid_b_d), .data_b(data_b_d));
  wire [7:0] rv = {ready_a_r, valid_b_r, data_b_r};
  wire [7:0] dv = {ready_a_d, valid_b_d, data_b_d};
  wire [7:0] cmask = {8{1'b1}};
  integer errors = 0, samples = 0;
  integer erra [0:0];
  integer ai_;
  initial for (ai_ = 0; ai_ < 0; ai_ = ai_ + 1) erra[ai_] = 0;
  reg chk_en = 1'b1;
  reg [7:0] rm, dm;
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

    integer i, k, pv, ph;
    ncyc(3); rst_n = 1; valid_a = 1; data_a = 1; ncyc(2);          // bits presented right after release
    for (i = 0; i < 24; i = i + 1) begin data_a = $urandom; cyc; end
    valid_a = 0; ncyc(3);
    // all-ones / all-zeros / alternating words
    valid_a = 1; data_a = 1; ncyc(6); data_a = 0; ncyc(6); for (i = 0; i < 12; i = i + 1) begin data_a = i[0]; cyc; end
    valid_a = 0; ncyc(2);
    for (k = 0; k < 120; k = k + 1) begin
      pv = 10 + ($urandom % 91);
      ph = 20 + ($urandom % 100);
      for (i = 0; i < ph; i = i + 1) begin
        valid_a = (($urandom % 100) < pv); data_a = $urandom; cyc;
      end
      case ($urandom % 6)
        0: begin rst_n = 0; cyc; rst_n = 1; end
        1: begin rst_n = 0; #2; rst_n = 1; #1; end
        2: begin rst_n = 0; ncyc(2 + $urandom % 3); rst_n = 1; valid_a = 1; ncyc(14); end
        default: ;
      endcase
    end
    ncyc(3);
    $finish;
  end
  final begin
    $display("Simulation finished at %0t ns", $time);
    $display("Mismatches: %0d in %0d samples", best_err(0), samples);
  end
endmodule
