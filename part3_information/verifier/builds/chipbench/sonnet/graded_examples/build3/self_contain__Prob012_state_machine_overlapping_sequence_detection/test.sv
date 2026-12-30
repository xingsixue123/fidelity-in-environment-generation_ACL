`timescale 1ns/1ps
// Testbench for the overlapping 1011 sequence detector.
// Clock period 10 (posedge at 5,15,..). Inputs change at posedge+2; outputs compared at +1, +3, +9.
// The spec only says "reset is active low" (sync/async not stated): in the cycle in which rst falls the
// checks at +3/+9 are skipped, so both styles are accepted; every reset is held across >=1 clock edge.
module tb;
  reg clk = 1'b0;
  always #5 clk = ~clk;

  reg  rst;
  reg  data;
  wire flag_ref, flag_dut;

  RefModule u_ref (.clk(clk), .rst(rst), .data(data), .flag(flag_ref));
  TopModule u_dut (.clk(clk), .rst(rst), .data(data), .flag(flag_dut));

  integer errors  = 0;
  integer samples = 0;
  reg     mask    = 1'b0;   // 1 in the cycle in which rst has just been asserted (before the first edge seeing it)

  task automatic check;
    begin
      samples = samples + 1;
      if (!mask && flag_ref !== 1'bx && flag_ref !== flag_dut) begin
        errors = errors + 1;
        if (errors <= 10)
          $display("MISMATCH t=%0t rst=%b data=%b flag ref=%b dut=%b", $time, rst, data, flag_ref, flag_dut);
      end
    end
  endtask

  always @(posedge clk) begin
    mask = 1'b0;
    #1 check;
    #2 check;
    #6 check;
  end

  // one clock cycle of stimulus: wait for the edge, then change inputs at +2
  task automatic step(input r, input d);
    begin
      @(posedge clk); #2;
      if (rst !== 1'b0 && r === 1'b0) mask = 1'b1;
      rst = r; data = d;
    end
  endtask

  reg [31:0] seed = 32'h1011_c0de;
  function automatic integer rndn(input integer n);   // 0..n-1
    reg [31:0] t;
    begin
      t = $random(seed);
      rndn = t[30:0] % n;
    end
  endfunction

  // send the nbits low bits of v, MSB first
  task automatic send(input [31:0] v, input integer nbits);
    integer b;
    begin
      for (b = nbits - 1; b >= 0; b = b - 1) step(1'b1, v[b]);
    end
  endtask

  integer i, j, k, p, hold;
  initial begin
    rst = 1'b0; data = 1'b0;
    step(0, 1); step(0, 0); step(0, 1);
    step(1, 0);
    // directed streams
    send(32'b10110111, 8);                 // two overlapping detections
    send(32'b0000, 4);
    send(32'b1011011011, 10);              // overlapping chain
    send(32'b0000, 4);
    send(32'b1010110, 7);
    send(32'b1111011, 7);
    send(32'b1101101011, 10);
    send(32'b0, 8);
    send(32'hFFFF, 16);
    send(32'b0, 8);
    for (i = 0; i < 8; i = i + 1) send(32'b10, 2);
    send(32'b1011, 4); send(32'b1011, 4); send(32'b1011, 4); send(32'b0, 4);
    send(32'b101, 3); send(32'b0, 1); send(32'b11, 2); send(32'b0, 4);

    // exhaustive 10-bit strings, each started from reset and followed by 2 zero bits (flush the pipeline)
    for (i = 0; i < 1024; i = i + 1) begin
      step(0, i[0]);
      send(i, 10);
      send(32'b0, 2);
    end

    // exhaustive prefix(5 bits) / reset (1 or 2 cycles) / suffix(5 bits)
    for (i = 0; i < 32; i = i + 1) begin
      for (j = 0; j < 32; j = j + 1) begin
        send(i, 5);
        step(0, j[0]);
        if ((i + j) % 3 == 0) step(0, j[1]);
        send(j, 5);
        send(32'b0, 2);
      end
    end

    // reset in each cycle around a detection (accept state / flag cycle / following cycle)
    for (k = 0; k < 6; k = k + 1) begin
      send(32'b0, 3);
      send(32'b1011, 4);
      for (p = 0; p < k; p = p + 1) step(1, p % 2);
      step(0, 1);
      send(32'b011, 3);                    // would be a detection without the reset
      send(32'b1011, 4);
      send(32'b00, 2);
    end
    // reset in the middle of "1011" at every position followed by the remaining bits
    for (k = 1; k < 4; k = k + 1) begin
      send(32'b1011 >> (4 - k), k);
      step(0, 1);
      send(32'b1011 & ((1 << (4 - k)) - 1), 4 - k);
      send(32'b0, 3);
    end

    // random streams with varied density and random resets
    for (i = 0; i < 9; i = i + 1) begin
      for (k = 0; k < 2500; k = k + 1) begin
        p = rndn(1000);
        if (p < 12) begin
          hold = 1 + rndn(2);
          for (j = 0; j < hold; j = j + 1) step(0, rndn(2));
        end else begin
          case (i % 3)
            0: step(1, rndn(2));
            1: step(1, rndn(4) != 0);
            default: step(1, rndn(4) == 0);
          endcase
        end
      end
    end
    step(1, 0); step(1, 0); step(1, 0); step(1, 0);
    @(posedge clk); #20;
    $finish;
  end

  initial begin #200_000_000; $display("TIMEOUT"); $finish; end

  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
