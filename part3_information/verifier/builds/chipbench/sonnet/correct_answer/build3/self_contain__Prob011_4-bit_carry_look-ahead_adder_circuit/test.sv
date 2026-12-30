`timescale 1ns/1ps
// Exhaustive test (2^9 input combinations) of the 4-bit carry look-ahead adder: {CO,S} = A_in + B_in + C_1.
// Each combination is applied in two different orders; inputs change at posedge+1 and posedge+6,
// outputs are compared at posedge+4 and posedge+9.
module tb;
  reg clk = 0;
  always #5 clk = ~clk;

  reg  [3:0] A_in, B_in;
  reg        C_1;
  wire [3:0] S_r, S_d;
  wire       CO_r, CO_d;

  RefModule ref_i (.A_in(A_in), .B_in(B_in), .C_1(C_1), .S(S_r), .CO(CO_r));
  TopModule dut_i (.A_in(A_in), .B_in(B_in), .C_1(C_1), .S(S_d), .CO(CO_d));

  integer errors = 0;
  integer samples = 0;
  reg chk_en = 0;

  task check;
    begin
      if (chk_en) begin
        samples = samples + 1;
        if ({CO_r, S_r} !== {CO_d, S_d}) begin
          errors = errors + 1;
          if (errors <= 10)
            $display("ERR t=%0t A=%h B=%h Cin=%b exp={CO=%b,S=%h} got={CO=%b,S=%h}", $time, A_in, B_in, C_1, CO_r, S_r, CO_d, S_d);
        end
      end
    end
  endtask

  always @(posedge clk) begin
    #4 check();
    #5 check();
  end

  task apply(input [8:0] v);
    begin
      {A_in, B_in, C_1} = v;
    end
  endtask

  integer c;
  reg [8:0] v1, v2;
  initial begin
    #1 apply(9'd0);           // X -> value change event at t=1ns
    @(posedge clk); #1;
    chk_en = 1;
    for (c = 0; c < 512; c = c + 1) begin
      v1 = c[8:0];
      v2 = (c * 205 + 91) & 9'h1FF;
      apply(v1);
      #5 apply(v2);
      @(posedge clk); #1;
    end
    for (c = 0; c < 512; c = c + 1) begin
      v1 = (c * 311 + 17) & 9'h1FF;
      v2 = (c * 77 + 3) & 9'h1FF;
      apply(v1);
      #5 apply(v2);
      @(posedge clk); #1;
    end
    // carry-ripple stress: all-ones / alternating patterns with toggling carry-in
    for (c = 0; c < 64; c = c + 1) begin
      apply({4'hF, 4'h0, c[0]});
      #5 apply({4'hF, 4'h0, ~c[0]});
      @(posedge clk); #1;
      apply({4'h5, 4'hA, c[1]});
      #5 apply({4'hA, 4'h5, ~c[1]});
      @(posedge clk); #1;
      apply({4'hF, 4'hF, c[2]});
      #5 apply({4'h7, 4'h8, c[0]});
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
