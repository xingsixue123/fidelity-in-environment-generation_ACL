`timescale 1ns/1ps
`default_nettype wire
module tb;
  reg clk = 0;
  always #5 clk = ~clk;

  reg        rst_n, read_en, write_en;
  reg  [7:0] read_addr, write_addr;
  reg  [3:0] write_data;
  wire [3:0] read_data_ref, read_data_dut;

  RefModule u_ref (.clk(clk), .rst_n(rst_n), .read_en(read_en), .write_en(write_en), .read_addr(read_addr),
                   .write_addr(write_addr), .write_data(write_data), .read_data(read_data_ref));
  TopModule u_dut (.clk(clk), .rst_n(rst_n), .read_en(read_en), .write_en(write_en), .read_addr(read_addr),
                   .write_addr(write_addr), .write_data(write_data), .read_data(read_data_dut));

  // x bits of the reference are don't-care (see ref.sv); x/z in the DUT where the ref is known is a mismatch
  function automatic bit mism(input [63:0] r, input [63:0] d);
    mism = 0;
    if (r !== d) begin
      if ((^r) !== 1'bx) mism = 1;
      else
        for (int i = 0; i < 64; i++)
          if (r[i] !== 1'bx && r[i] !== 1'bz && r[i] !== d[i]) mism = 1;
    end
  endfunction

  integer errors = 0, samples = 0;
  reg chk_en = 0;
  task automatic compare;
    if (chk_en) begin
      samples++;
      if (mism(read_data_ref, read_data_dut)) begin
        errors++;
        if (errors <= 10)
          $display("MISMATCH t=%0t rst_n=%b ren=%b ra=%0d wen=%b wa=%0d wd=%h read_data ref=%b dut=%b",
                   $time, rst_n, read_en, read_addr, write_en, write_addr, write_data, read_data_ref, read_data_dut);
      end
    end
  endtask
  // 4 sample points per cycle: posedge+1, +3, negedge+1 (+6), +9. Inputs change only at +2 / +4 / +7.
  always @(posedge clk) begin #1 compare; #2 compare; end
  always @(negedge clk) begin #1 compare; #3 compare; end

  // One clock cycle: sets the inputs seen by the NEXT posedge.
  //   rt: when rst_n changes: 0 -> posedge+2, 1 -> +4, 2 -> +7, 3 -> low pulse from +2 to +7 (async reset, no clock edge inside)
  //   late: all non-reset inputs show random garbage from +2 until +7 and take their real values only at +7.
  //   (When rst_n rises at +2/+4 the inputs are always already final, so a design that evaluates its write at the
  //    reset-release instant cannot see a stale/garbage write.)
  task automatic cyc(input rn, input ren, input wen, input [7:0] ra, input [7:0] wa, input [3:0] wd,
                     input integer rt, input late);
    reg lt;
    begin
      lt = late && !(rn && !rst_n && rt < 2);
      @(posedge clk); #2;
      if (lt) begin
        read_en = $urandom; write_en = $urandom; read_addr = $urandom; write_addr = $urandom; write_data = $urandom;
      end else begin
        read_en = ren; write_en = wen; read_addr = ra; write_addr = wa; write_data = wd;
      end
      if (rt == 0) rst_n = rn;
      if (rt == 3) rst_n = 0;
      #2;
      if (rt == 1) rst_n = rn;
      #3;
      read_en = ren; write_en = wen; read_addr = ra; write_addr = wa; write_data = wd;
      if (rt == 2) rst_n = rn;
      if (rt == 3) rst_n = 1;
    end
  endtask

  // normal cycle: addresses are forced into 0..7 when the corresponding enable is high (addresses >= 8 are unspecified),
  // when the enable is low the (possibly out-of-range) address is passed through untouched
  task automatic go(input ren, input wen, input [7:0] ra, input [7:0] wa, input [3:0] wd);
    reg [7:0] ra2, wa2;
    begin
      ra2 = ren ? {5'b0, ra[2:0]} : ra;
      wa2 = wen ? {5'b0, wa[2:0]} : wa;
      cyc(1, ren, wen, ra2, wa2, wd, $urandom % 3, $urandom);
    end
  endtask

  // len>=1: len clock edges with rst_n low (random activity); len==0: async pulse with no clock edge inside reset
  task automatic do_reset(input integer len, input integer rt);
    reg ren, wen;
    begin
      if (len == 0) begin
        ren = $urandom; wen = $urandom;
        cyc(1, ren, wen, ren ? ($urandom % 8) : $urandom, wen ? ($urandom % 8) : $urandom, $urandom, 3, $urandom);
      end else
        for (int j = 0; j < len; j++) begin
          ren = $urandom; wen = $urandom;
          cyc(0, ren, wen, ren ? ($urandom % 8) : $urandom, wen ? ($urandom % 8) : $urandom, $urandom, (j == 0) ? rt : 0, $urandom);
        end
    end
  endtask

  function automatic [3:0] dat(input integer x);
    dat = x * 5 + 3;
  endfunction

  // random phase: pr/pw = read/write enable probability (percent), pool = number of distinct addresses used (1..8),
  // prst = reset probability per mille
  task automatic rnd(input integer n, input integer pr, input integer pw, input integer pool, input integer prst);
    integer k;
    reg ren, wen;
    reg [7:0] ra, wa;
    reg [3:0] wd;
    begin
      for (k = 0; k < n; k++) begin
        if (($urandom % 1000) < prst) do_reset($urandom % 4, $urandom % 3);
        ren = ($urandom % 100) < pr;
        wen = ($urandom % 100) < pw;
        ra = ren ? ($urandom % pool) : $urandom;
        wa = wen ? ($urandom % pool) : $urandom;
        case ($urandom % 8)
          0: wd = 4'h0;
          1: wd = 4'hF;
          default: wd = $urandom;
        endcase
        go(ren, wen, ra, wa, wd);
      end
    end
  endtask

  integer a, b, k;
  initial begin
    rst_n = 1; read_en = 0; write_en = 0; read_addr = 0; write_addr = 0; write_data = 0;
    do_reset(3, 0);
    chk_en = 1;
    // 1. everything reads 0000 after reset / initialisation (all 8 locations, ascending then descending)
    for (a = 0; a < 8; a++) go(1, 0, a, $urandom, $urandom);
    for (a = 7; a >= 0; a--) go(1, 0, a, $urandom, $urandom);
    // read_data holds while read_en is low (addresses, including >= 8, are ignored)
    for (a = 0; a < 6; a++) go(0, 0, $urandom, $urandom, $urandom);
    // 2. fill the RAM with distinct values (no reads: read_data holds 0000), then read back in different orders
    for (a = 0; a < 8; a++) go(0, 1, $urandom, a, dat(a));
    for (a = 0; a < 8; a++) go(1, 0, a, $urandom, $urandom);
    for (a = 7; a >= 0; a--) go(1, 0, a, $urandom, $urandom);
    for (a = 0; a < 8; a++) go(1, 0, (a * 3) % 8, $urandom, $urandom);
    // one-cycle read latency / hold: read value, then drop read_en while the location is overwritten
    for (a = 0; a < 8; a++) begin
      go(1, 0, a, $urandom, $urandom);              // read_data <= mem[a] (old value)
      go(0, 1, (a + 1) % 8, a, ~dat(a));            // overwrite mem[a], read_en=0: read_data still the old value
      go(0, 0, a, a, 4'h5);                         // idle: nothing happens
      go(1, 0, a, $urandom, $urandom);              // now the new value
      go(0, 0, $urandom, $urandom, $urandom);
    end
    // 3. write_en gating: data/address toggling with write_en=0 must not write
    for (a = 0; a < 8; a++) begin
      go(0, 0, $urandom, a, 4'h0);
      go(0, 0, $urandom, a, 4'hF);
      go(1, 0, a, a, 4'h6);
      go(1, 0, a, a, 4'h9);
    end
    // 4. overwrite sequences: back-to-back writes to the same address, then read; value 0 and F written explicitly
    for (a = 0; a < 8; a++) begin
      go(0, 1, 0, a, 4'hF); go(0, 1, 0, a, 4'h0); go(0, 1, 0, a, 4'hA); go(0, 1, 0, a, 4'h5);
      go(1, 0, a, 0, 0);
      go(0, 1, 0, a, 4'h0); go(1, 0, a, 0, 0);
      go(0, 1, 0, a, 4'hF); go(1, 0, a, 0, 0); go(1, 0, a, 0, 0);
    end
    // 5. simultaneous read and write, every (read address, write address) pair (the equal pair is unspecified: ignored by the ref)
    for (a = 0; a < 8; a++)
      for (b = 0; b < 8; b++) begin
        go(1, 1, a, b, dat(a * 8 + b));
        go(1, 0, b, 0, 0);
        go(1, 0, a, 0, 0);
      end
    // read right after write (next cycle), write to the address read in the previous cycle, etc.
    for (a = 0; a < 8; a++) begin
      go(0, 1, 0, a, 4'h3 + a[3:0]);
      go(1, 1, a, (a + 3) % 8, 4'hC);
      go(1, 1, (a + 3) % 8, a, 4'h1);
      go(1, 0, a, 0, 0);
    end
    // 6. reset while read_data is non-zero and the RAM is filled: read_data clears asynchronously, reads of locations that
    //    were non-zero are unspecified afterwards (cleared or kept), but zero-valued ones and re-written ones are checked
    for (k = 0; k < 24; k++) begin
      for (a = 0; a < 8; a++) go(0, 1, 0, a, dat(a + k));
      go(1, 0, k % 8, 0, 0);
      go(0, 0, 0, 0, 0);
      do_reset((k % 4), k % 3);
      for (a = 0; a < 8; a++) go(1, 0, a, 0, 0);               // read everything again
      for (a = 0; a < 8; a++) go(0, 1, 0, a, dat(a * 7 + k));  // re-write
      for (a = 0; a < 8; a++) go(1, 0, a, 0, 0);
    end
    // reset with no writes before it (RAM contents zero): contents must read 0000, only read_data is cleared
    for (k = 0; k < 6; k++) begin
      do_reset(1, 0);
      for (a = 0; a < 8; a++) go(1, 0, a, 0, 0);
      go(0, 0, 0, 0, 0);
      do_reset(1 + (k % 2), k % 3);
      for (a = 0; a < 8; a++) go(1, 0, a, 0, 0);
    end
    // 7. random phases (different enable rates / address pools / reset rates)
    rnd(3000, 50, 50, 8, 0);
    rnd(3000, 70, 30, 8, 0);
    rnd(3000, 30, 70, 8, 0);
    rnd(3000, 60, 60, 3, 0);
    rnd(2000, 80, 80, 2, 0);
    rnd(3000, 50, 50, 8, 6);
    rnd(3000, 60, 40, 4, 12);
    rnd(3000, 50, 30, 8, 25);
    rnd(2000, 90, 20, 8, 3);
    rnd(2000, 20, 90, 8, 3);
    for (a = 0; a < 8; a++) go(1, 0, a, 0, 0);
    @(posedge clk); #9;
    $finish;
  end

  final $display("Mismatches: %0d in %0d samples", errors, samples);
  initial begin #50_000_000; $display("TIMEOUT"); $finish; end
endmodule
