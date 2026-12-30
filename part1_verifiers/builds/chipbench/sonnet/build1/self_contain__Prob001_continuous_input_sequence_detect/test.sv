`timescale 1ns/1ps
module tb;
  reg clk = 1'b0;
  always #5 clk = ~clk;
  reg rst_n = 1'b0;
  reg a = 1'b0;
  wire match_r, match_d;

  task sendbits(input [7:0] v, input integer n);
    integer j;
    begin for (j = n - 1; j >= 0; j = j - 1) begin a = v[j]; cyc; end end
  endtask

  RefModule ref0 (.clk(clk), .rst_n(rst_n), .a(a), .match(match_r));
  TopModule dut (.clk(clk), .rst_n(rst_n), .a(a), .match(match_d));
  wire [0:0] rv = {match_r};
  wire [0:0] dv = {match_d};
  wire [0:0] cmask = {1{1'b1}};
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
    ncyc(3); rst_n = 1; ncyc(2);
    sendbits(8'b0111_0001, 8); ncyc(3);
    sendbits(8'b0111_0001, 8); sendbits(8'b0111_0001, 8); ncyc(3);       // back to back
    sendbits(8'b0011_1000, 8); sendbits(8'b1011_1000, 8); sendbits(8'b0111_0000, 8); sendbits(8'b1111_0001, 8); ncyc(2);
    sendbits(8'b0111_0001, 8); sendbits(8'b0111_0001, 7); sendbits(8'b0111_0001, 8); ncyc(2);
    // reset clears the shift register to zero: seven bits 1110001 after reset complete the pattern
    rst_n = 0; cyc; rst_n = 1; sendbits(8'b1110001, 7); ncyc(3);
    sendbits(8'b0111_0001, 3); rst_n = 0; #2; rst_n = 1; sendbits(8'b1110001, 7); ncyc(3);
    sendbits(8'b0101_0101, 8); rst_n = 0; cyc; cyc; rst_n = 1; sendbits(8'b1110001, 7); ncyc(3);
    rst_n = 0; cyc; rst_n = 1; sendbits(8'b110001, 6); ncyc(3);
    for (i = 0; i < 4000; i = i + 1) begin
      r = $urandom % 12;
      if (r < 3) sendbits(8'b0111_0001, 8);
      else if (r == 3) sendbits(8'b0111_0001 ^ (8'd1 << ($urandom % 8)), 8);
      else if (r == 4) begin sendbits(8'b0111_0001, $urandom % 8); rst_n = 0; cyc; rst_n = 1; end   // sync-length reset
      else if (r == 5) begin sendbits(8'b0111_0001, $urandom % 8); rst_n = 0; #2; rst_n = 1; #1; end // glitch reset between edges
      else begin a = $urandom; cyc; end
    end
    ncyc(3);
    $finish;
  end
  final begin
    $display("Simulation finished at %0t ns", $time);
    $display("Mismatches: %0d in %0d samples", best_err(0), samples);
  end
endmodule
