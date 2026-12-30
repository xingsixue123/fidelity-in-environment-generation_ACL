`timescale 1ns/1ps
// Exhaustive test (all 256 values of A, B = A*0xFB as an exact 16-bit value, no truncation needed since 255*251 < 2^16).
// Every value applied in several orders; inputs change at posedge+1 and posedge+6, outputs compared at posedge+4 and +9.
module tb;
  reg clk = 0;
  always #5 clk = ~clk;

  reg  [7:0]  A;
  wire [15:0] B_r, B_d;

  RefModule ref_i (.A(A), .B(B_r));
  TopModule dut_i (.A(A), .B(B_d));

  integer errors = 0;
  integer samples = 0;
  reg chk_en = 0;

  task check;
    begin
      if (chk_en) begin
        samples = samples + 1;
        if (B_r !== B_d) begin
          errors = errors + 1;
          if (errors <= 10)
            $display("ERR t=%0t A=%0d exp=%0d got=%0d", $time, A, B_r, B_d);
        end
      end
    end
  endtask

  always @(posedge clk) begin
    #4 check();
    #5 check();
  end

  integer c, k;
  initial begin
    #1 A = 8'd0;               // X -> value change event at t=1ns
    @(posedge clk); #1;
    chk_en = 1;
    // pass 1: counting order / permuted order (two values per cycle)
    for (c = 0; c < 256; c = c + 1) begin
      A = c[7:0];
      #5 A = (c * 37 + 11) & 8'hFF;
      @(posedge clk); #1;
    end
    // pass 2: descending / another permutation
    for (c = 0; c < 256; c = c + 1) begin
      A = 8'd255 - c[7:0];
      #5 A = (c * 101 + 29) & 8'hFF;
      @(posedge clk); #1;
    end
    // pass 3: single-bit walking and adjacent transitions
    for (c = 0; c < 256; c = c + 1) begin
      A = 8'h01 << (c % 8);
      #5 A = (8'h01 << ((c + 3) % 8)) ^ c[7:0];
      @(posedge clk); #1;
    end
    // pass 4: every value, held for a full cycle (stable inputs between edges)
    for (c = 0; c < 256; c = c + 1) begin
      A = (c * 173 + 7) & 8'hFF;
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
