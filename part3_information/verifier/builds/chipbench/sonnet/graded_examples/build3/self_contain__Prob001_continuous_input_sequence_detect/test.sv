`timescale 1ns/1ps
module tb;
  reg clk = 1'b0;
  always #5 clk = ~clk;

  reg  rst_n;
  reg  a;
  wire match_ref, match_dut;

  RefModule u_ref (.clk(clk), .rst_n(rst_n), .a(a), .match(match_ref));
  TopModule u_dut (.clk(clk), .rst_n(rst_n), .a(a), .match(match_dut));

  integer errors  = 0;
  integer samples = 0;

  // pend: rst_n has just been asserted and no clock edge has sampled it low yet.
  // The prompt does not say whether the reset is applied asynchronously or at the
  // next clock edge, so the (tolerated) window is not compared.
  reg pend = 1'b1;

  task automatic check;
    begin
      samples = samples + 1;
      if (!pend && (match_ref === 1'b0 || match_ref === 1'b1) && (match_ref !== match_dut)) begin
        errors = errors + 1;
        if (errors <= 10) $display("MISMATCH t=%0t rst_n=%b a=%b ref=%b dut=%b", $time, rst_n, a, match_ref, match_dut);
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
  task automatic step(input r, input x);
    begin
      @(posedge clk); #2;
      if (!r && rst_n) pend = 1'b1;
      rst_n = r; a = x;
    end
  endtask

  // send n bits of v, MSB (= first received bit) first
  task automatic feed(input [31:0] v, input integer n);
    integer i;
    begin
      for (i = n - 1; i >= 0; i = i - 1) step(1'b1, v[i]);
    end
  endtask

  localparam [7:0] PAT = 8'b0111_0001;

  reg [31:0] seed = 32'h0BAD_CAFE;
  integer k, j, w, run;
  reg [31:0] rnd;

  initial begin
    rst_n = 1'b0; a = 1'b0;
    step(1'b0, 1'b1); step(1'b0, 1'b0); step(1'b0, 1'b1);

    // plain occurrences, different surrounding context
    feed(8'b0, 8);  feed(PAT, 8);  feed(8'b0, 5);
    feed(8'hFF, 8); feed(PAT, 8);  feed(8'hFF, 5);
    // back-to-back and overlapping occurrences (2-bit overlap: ...01 | 01...)
    feed(PAT, 8); feed(PAT, 8); feed(PAT, 8); feed(8'b0, 4);
    feed(14'b01110001110001, 14); feed(8'b0, 3);
    feed(PAT, 8); feed(6'b110001, 6); feed(6'b110001, 6); feed(8'b0, 3);
    // near misses: every single-bit flip of the pattern, embedded in ones and zeros
    for (k = 0; k < 8; k = k + 1) begin
      feed(8'hFF, 3); feed(PAT ^ (8'd1 << k), 8); feed(8'hFF, 3);
      feed(8'h00, 3); feed(PAT ^ (8'd1 << k), 8); feed(8'h00, 3);
    end
    // every 8-bit window in isolation: reset, then the 8 bits, then 2 idle cycles
    for (w = 0; w < 256; w = w + 1) begin
      step(1'b0, w[0]);
      feed(w, 8);
      step(1'b1, 1'b0); step(1'b1, 1'b1);
    end
    // reset clears the history: the zeros from reset count as received zeros
    step(1'b0, 1'b1); feed(7'b111_0001, 7); feed(8'h0, 3);       // 7 bits only -> match (leading 0 from reset)
    step(1'b0, 1'b1); feed(6'b11_0001, 6); feed(8'h0, 3);        // too short
    step(1'b0, 1'b0); feed(8'hFF, 2); feed(8'h00, 3); feed(8'hFF, 2);
    // pattern interrupted by reset at every position (reset cycle carries a=0 or a=1)
    for (k = 1; k < 8; k = k + 1) begin
      feed(8'h55, 3);
      feed(PAT >> (8 - k), k);        // first k bits of the pattern
      step(1'b0, PAT[7 - k]);          // 1-cycle reset instead of the next pattern bit
      feed(PAT << k, 8 - k);          // remaining bits of the pattern
      feed(8'h00, 3);
      step(1'b1, 1'b1);
    end
    for (k = 1; k < 8; k = k + 1) begin
      feed(8'hAA, 3);
      feed(PAT >> (8 - k), k);
      step(1'b0, 1'b0); step(1'b0, 1'b1);   // 2-cycle reset
      feed(PAT << k, 8 - k);
      feed(8'h00, 3);
    end
    // reset asserted in every cycle around a detection
    for (k = 0; k < 5; k = k + 1) begin
      feed(8'hFF, 2); feed(PAT, 8);
      for (j = 0; j < k; j = j + 1) step(1'b1, 1'b0);
      step(1'b0, 1'b0); step(1'b1, 1'b0); step(1'b1, 1'b0); feed(8'h0, 3);
    end
    // reset released and re-asserted quickly
    for (k = 0; k < 6; k = k + 1) begin
      step(1'b0, 1'b1); step(1'b1, PAT[7]); step(1'b0, 1'b0); step(1'b1, 1'b1); feed(PAT, 8);
    end

    // constrained random: bursts of random bits, pattern fragments, occasional resets
    for (k = 0; k < 6000; k = k + 1) begin
      rnd = $random(seed);
      case (rnd[3:0])
        4'd0, 4'd1, 4'd2: feed(PAT, 8);
        4'd3:             feed(PAT >> rnd[6:4], 8 - rnd[6:4]);       // front part (to build overlaps)
        4'd4:             feed(PAT ^ (8'd1 << rnd[6:4]), 8);          // near miss
        4'd5:             begin step(1'b0, rnd[7]); if (rnd[8]) step(1'b0, rnd[9]); end
        4'd6:             feed(6'b110001, 6);
        default:          begin
                            run = 1 + rnd[7:4] % 6;
                            for (j = 0; j < run; j = j + 1) step(1'b1, $random(seed));
                          end
      endcase
    end
    for (k = 0; k < 4000; k = k + 1) begin
      rnd = $random(seed);
      step((rnd[7:0] != 8'd0), rnd[8]);
      if (rnd[7:0] == 8'd0 && rnd[9]) step(1'b0, rnd[10]);
    end
    step(1'b1, 1'b0); step(1'b1, 1'b0); step(1'b1, 1'b0);
    @(posedge clk); #20;
    $finish;
  end

  initial begin
    #50_000_000;
    $display("TIMEOUT");
    $finish;
  end

  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
