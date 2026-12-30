`timescale 1ns/1ps
module tb;
  reg clk = 1'b0;
  always #5 clk = ~clk;

  reg  rst_n;
  reg  data;
  reg  data_valid;
  wire match_ref, match_dut;

  RefModule u_ref (.clk(clk), .rst_n(rst_n), .data(data), .data_valid(data_valid), .match(match_ref));
  TopModule u_dut (.clk(clk), .rst_n(rst_n), .data(data), .data_valid(data_valid), .match(match_dut));

  integer errors  = 0;
  integer samples = 0;

  // pend: rst_n has just been asserted and no clock edge has sampled it low yet.
  // The prompt does not say whether the reset is asynchronous or applied at the next
  // clock edge, so outputs are not compared inside that window.
  reg pend = 1'b1;

  task automatic check;
    begin
      samples = samples + 1;
      if (!pend && (match_ref === 1'b0 || match_ref === 1'b1) && (match_ref !== match_dut)) begin
        errors = errors + 1;
        if (errors <= 10) $display("MISMATCH t=%0t rst_n=%b data=%b valid=%b ref=%b dut=%b", $time, rst_n, data, data_valid, match_ref, match_dut);
      end
    end
  endtask

  always @(posedge clk) begin
    if (!rst_n) pend = 1'b0;
    #1 check;
    #2 check;
    #6 check;
  end

  // one clock cycle of stimulus: wait for the edge, then drive inputs at +2
  task automatic step(input r, input v, input d);
    begin
      @(posedge clk); #2;
      if (!r && rst_n) pend = 1'b1;
      rst_n = r; data_valid = v; data = d;
    end
  endtask

  // n valid bits of x (MSB first), every bit valid
  task automatic feed(input [31:0] x, input integer n);
    integer i;
    begin
      for (i = n - 1; i >= 0; i = i - 1) step(1'b1, 1'b1, x[i]);
    end
  endtask

  // n bits of x (MSB first); bit i is valid iff vm[i]; invalid cycles carry the data bit anyway
  task automatic feedv(input [31:0] x, input [31:0] vm, input integer n);
    integer i;
    begin
      for (i = n - 1; i >= 0; i = i - 1) step(1'b1, vm[i], x[i]);
    end
  endtask

  // n idle cycles with data_valid=0 and the given junk bit
  task automatic idle(input integer n, input d);
    integer i;
    begin
      for (i = 0; i < n; i = i + 1) step(1'b1, 1'b0, d);
    end
  endtask

  reg [31:0] seed = 32'h5EED_0004;
  integer k, j, g, v, run, dens;
  reg [31:0] rnd;

  initial begin
    rst_n = 1'b0; data = 1'b0; data_valid = 1'b0;
    step(1'b0, 1'b1, 1'b0); step(1'b0, 1'b1, 1'b1); step(1'b0, 1'b0, 1'b0);

    // plain detections and idle cycles after them
    feed(4'b0110, 4); idle(3, 1'b0); feed(4'b0110, 4); idle(2, 1'b1);
    feed(8'b0110_0110, 8);                      // back to back: 2 detections
    feed(12'b0110_0110_0110, 12); idle(2, 1'b0);
    feed(7'b0110110, 7); idle(3, 1'b0);          // no overlapping detection
    feed(10'b0110_0110_11, 10); idle(3, 1'b0);
    feed(8'b0100_0110, 8); feed(8'b0101_0110, 8); feed(9'b0111_0110_0, 9); idle(3, 1'b0);
    feed(5'b00110, 5); feed(6'b001100, 6); feed(7'b0011010, 7); idle(2, 1'b0);
    // gaps (invalid cycles, with garbage data) inside a sequence must be ignored
    feedv(4'b0110, 4'b1111, 4); idle(2, 1'b0);
    for (k = 1; k < 16; k = k + 1) begin
      // 0110 with one gap inserted at position k%5, gap data junk 0 or 1
      feed(2'b01, 2); idle(k % 3, k[0]); feed(2'b10, 2); idle(2, k[1]);
      feed(1'b0, 1); idle(1 + k % 3, k[0]); feed(3'b110, 3); idle(1 + (k % 2), 1'b1);
      feed(3'b011, 3); idle(k % 4, 1'b0); feed(1'b0, 1); idle(2, 1'b1);
    end
    // gap exactly in the accept cycle (valid low in the ACC state) with data 0 or 1, then more bits
    feed(4'b0110, 4); idle(1, 1'b0); feed(4'b0110, 4); idle(2, 1'b0);
    feed(4'b0110, 4); idle(1, 1'b1); feed(3'b110, 3); idle(2, 1'b0);
    feed(4'b0110, 4); idle(1, 1'b0); feed(3'b110, 3); idle(2, 1'b0);
    feed(4'b0110, 4); feed(4'b0110, 4); idle(1, 1'b0); feed(4'b0110, 4);
    feed(4'b0110, 4); feed(4'b1110, 4); feed(4'b0110, 4); idle(3, 1'b0);
    // the bit after the match is valid 0 -> starts a new search; valid 1 -> does not
    feed(5'b01100, 5); feed(3'b110, 3); idle(2, 1'b0);
    feed(5'b01101, 5); feed(3'b110, 3); idle(2, 1'b0);
    feed(5'b01100, 5); feed(4'b0110, 4); idle(2, 1'b0);
    // every data string of length 10 starting from reset (1024 strings), then 3 idle cycles
    for (g = 0; g < 1024; g = g + 1) begin
      step(1'b0, 1'b1, g[0]);
      feed(g, 10);
      idle(3, 1'b0);
    end
    // every valid mask x data string (length 6) starting from reset
    for (g = 0; g < 64; g = g + 1) begin
      for (v = 0; v < 64; v = v + 1) begin
        step(1'b0, 1'b0, 1'b1);
        feedv(g, v, 6);
        idle(2, g[1]);
      end
    end
    // reset in the middle of a sequence / around a detection
    for (k = 0; k < 4; k = k + 1) begin
      for (j = 1; j < 5; j = j + 1) begin
        feed(4'b0110 >> (4 - j), j);                 // first j bits
        for (run = 0; run < k; run = run + 1) step(1'b1, 1'b0, 1'b1);
        step(1'b0, 1'b1, 4'b0110 >> (3 - j));         // 1-cycle reset instead of the next bit
        feed(4'b0110 << j, 4 - j);                    // rest of the pattern: must not match
        idle(3, 1'b0);
        feed(4'b0110, 4); idle(2, 1'b0);              // fresh pattern after reset must match
      end
    end
    for (k = 0; k < 4; k = k + 1) begin
      feed(4'b0110, 4);
      for (j = 0; j < k; j = j + 1) step(1'b1, 1'b0, 1'b0);
      step(1'b0, 1'b1, 1'b0); step(1'b0, 1'b1, 1'b0); step(1'b1, 1'b1, 1'b0);
      feed(3'b110, 3); idle(2, 1'b0);
      feed(4'b0110, 4); step(1'b0, 1'b0, 1'b0); step(1'b1, 1'b1, 1'b0); feed(3'b110, 3); idle(2, 1'b0);
    end

    // constrained random with different valid densities
    for (dens = 0; dens < 4; dens = dens + 1) begin
      for (k = 0; k < 6000; k = k + 1) begin
        rnd = $random(seed);
        case (rnd[3:0])
          4'd0, 4'd1, 4'd2:  begin   // 0110 with random gaps
                               feed(1'b0, 1); if (rnd[4]) idle(rnd[6:5], rnd[7]);
                               feed(1'b1, 1); if (rnd[8]) idle(rnd[10:9], rnd[11]);
                               feed(1'b1, 1); if (rnd[12]) idle(rnd[14:13], rnd[15]);
                               feed(1'b0, 1);
                             end
          4'd3:              begin step(1'b0, rnd[7], rnd[8]); if (rnd[9]) step(1'b0, rnd[10], rnd[11]); end
          default:           begin
                               run = 1 + rnd[7:4] % 5;
                               for (j = 0; j < run; j = j + 1) begin
                                 rnd = $random(seed);
                                 case (dens)
                                   0: step(1'b1, 1'b1, rnd[0]);
                                   1: step(1'b1, rnd[1] | rnd[2], rnd[0]);
                                   2: step(1'b1, rnd[1], rnd[0]);
                                   default: step(1'b1, rnd[1] & rnd[2] & rnd[3], rnd[0]);
                                 endcase
                               end
                             end
        endcase
      end
    end
    for (k = 0; k < 3000; k = k + 1) begin
      rnd = $random(seed);
      step((rnd[7:0] != 8'd0), rnd[9] | rnd[10], rnd[8]);
    end
    idle(4, 1'b0);
    @(posedge clk); #20;
    $finish;
  end

  initial begin
    #100_000_000;
    $display("TIMEOUT");
    $finish;
  end

  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
