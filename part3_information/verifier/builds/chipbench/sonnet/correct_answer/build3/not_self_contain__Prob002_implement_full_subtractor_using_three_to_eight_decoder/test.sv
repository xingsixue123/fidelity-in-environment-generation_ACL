`timescale 1ns/1ps
// NOTE: decoder_38 is part of the candidate's own file (the prompt asks the designer to include it); it is deliberately
// not defined here.
module tb;
  reg clk = 0;
  always #5 clk = ~clk;

  reg A, B, Ci;
  wire r_D, r_Co, d_D, d_Co;

  RefModule rm (.A(A), .B(B), .Ci(Ci), .D(r_D), .Co(r_Co));
  TopModule dut (.A(A), .B(B), .Ci(Ci), .D(d_D), .Co(d_Co));

  integer errors = 0, samples = 0;
  reg chk_en = 0;

  task check;
    begin
      if (chk_en) begin
        samples = samples + 1;
        if ({r_D, r_Co} !== {d_D, d_Co}) begin
          errors = errors + 1;
          if (errors <= 10)
            $display("ERR t=%0t A=%b B=%b Ci=%b ref D=%b Co=%b dut D=%b Co=%b", $time, A, B, Ci, r_D, r_Co, d_D, d_Co);
        end
      end
    end
  endtask

  always @(posedge clk) begin
    #4 check();
    #5 check();
  end

  task apply(input [2:0] v);
    begin
      @(posedge clk); #1;
      {A, B, Ci} = v;
      chk_en = 1;
    end
  endtask

  integer i, j, k;
  initial begin
    // every input combination, in order and reversed
    for (i = 0; i < 8; i = i + 1) apply(i[2:0]);
    for (i = 7; i >= 0; i = i - 1) apply(i[2:0]);
    // every ordered pair of combinations (all transitions, including single, double and triple bit flips)
    for (i = 0; i < 8; i = i + 1)
      for (j = 0; j < 8; j = j + 1) begin
        apply(i[2:0]);
        apply(j[2:0]);
      end
    // every ordered triple (hold for two cycles each)
    for (i = 0; i < 8; i = i + 1)
      for (j = 0; j < 8; j = j + 1)
        for (k = 0; k < 8; k = k + 1) begin
          apply(i[2:0]); apply(j[2:0]); apply(j[2:0]); apply(k[2:0]);
        end
    // two vectors per cycle (second one applied at posedge+6): every ordered pair, compared at +4 and +9
    for (i = 0; i < 8; i = i + 1)
      for (j = 0; j < 8; j = j + 1) begin
        @(posedge clk); #1;
        {A, B, Ci} = i[2:0];
        #5 {A, B, Ci} = j[2:0];
      end
    // random
    for (i = 0; i < 3000; i = i + 1) apply($urandom);
    @(posedge clk); #20;
    $finish;
  end

  final $display("Mismatches: %0d in %0d samples", errors, samples);

  initial begin
    #10000000;
    $display("TIMEOUT");
    $finish;
  end
endmodule
