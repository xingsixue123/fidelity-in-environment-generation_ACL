`timescale 1ns/1ps
// Exhaustive test of the 4:1 mux (2^10 input combinations), each combination applied in two different
// orders; inputs change at posedge+1 and posedge+6, outputs compared at posedge+4 and posedge+9.
module tb;
  reg clk = 0;
  always #5 clk = ~clk;

  reg  [1:0] d0, d1, d2, d3, sel;   // X until the first vector is applied at t=1ns
  wire [1:0] mo_r, mo_d;

  RefModule ref_i (.d0(d0), .d1(d1), .d2(d2), .d3(d3), .sel(sel), .mux_out(mo_r));
  TopModule dut_i (.d0(d0), .d1(d1), .d2(d2), .d3(d3), .sel(sel), .mux_out(mo_d));

  integer errors = 0;
  integer samples = 0;
  reg chk_en = 0;

  task check;
    begin
      if (chk_en) begin
        samples = samples + 1;
        if (mo_r !== mo_d) begin
          errors = errors + 1;
          if (errors <= 10)
            $display("ERR t=%0t d0=%b d1=%b d2=%b d3=%b sel=%b exp=%b got=%b", $time, d0, d1, d2, d3, sel, mo_r, mo_d);
        end
      end
    end
  endtask

  always @(posedge clk) begin
    #4 check();
    #5 check();
  end

  task apply(input [9:0] v);
    begin
      {d0, d1, d2, d3, sel} = v;
    end
  endtask

  integer c, k, rr;
  reg [9:0] v1, v2;
  initial begin
    #1 apply(10'd0);          // a change event (X -> value) so that always @(*) designs evaluate
    @(posedge clk); #1;
    chk_en = 1;
    // pass 1: counting order / permuted order, two vectors per cycle
    for (c = 0; c < 1024; c = c + 1) begin
      v1 = c[9:0];
      v2 = (c * 617 + 331) & 10'h3FF;
      apply(v1);
      #5 apply(v2);
      @(posedge clk); #1;
    end
    // pass 2: other permutation, slots swapped
    for (c = 0; c < 1024; c = c + 1) begin
      v1 = (c * 421 + 77) & 10'h3FF;
      v2 = (c * 997 + 5) & 10'h3FF;
      apply(v1);
      #5 apply(v2);
      @(posedge clk); #1;
    end
    // pass 3: single-input-field changes (one field at a time) from a random base
    rr = 32'h1234567;
    for (c = 0; c < 600; c = c + 1) begin
      rr = rr * 1103515245 + 12345;
      k = (rr >> 16) % 5;
      case (k)
        0: d0 = d0 ^ (((rr >> 8) & 3) | 1);
        1: d1 = d1 ^ (((rr >> 8) & 3) | 1);
        2: d2 = d2 ^ (((rr >> 8) & 3) | 1);
        3: d3 = d3 ^ (((rr >> 8) & 3) | 1);
        default: sel = sel + 1 + ((rr >> 12) & 1);
      endcase
      #5;
      rr = rr * 1103515245 + 12345;
      sel = (rr >> 17) & 3;
      @(posedge clk); #1;
    end
    @(posedge clk); #1;
    @(posedge clk); #1;
    $finish;
  end

  initial begin
    #200000;
    $display("TIMEOUT");
    $finish;
  end

  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
