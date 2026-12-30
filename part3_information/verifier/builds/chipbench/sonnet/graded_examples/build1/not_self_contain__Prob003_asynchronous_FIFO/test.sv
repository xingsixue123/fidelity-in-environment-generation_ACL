`timescale 1ns/1ps
`default_nettype wire

// The dual-port RAM that the prompt says is "provided" (candidates must not define it): exact copy of the prompt module.
module dual_port_RAM #(parameter DEPTH = 16,
   parameter WIDTH = 8)(
 input wclk
,input wenc
,input [$clog2(DEPTH)-1:0] waddr
,input [WIDTH-1:0] wdata
,input rclk
,input renc
,input [$clog2(DEPTH)-1:0] raddr
,output reg [WIDTH-1:0] rdata
);

reg [WIDTH-1:0] RAM_MEM [0:DEPTH-1];

always @(posedge wclk) begin
if(wenc)
RAM_MEM[waddr] <= wdata;
end

always @(posedge rclk) begin
if(renc)
rdata <= RAM_MEM[raddr];
end

endmodule

module tb;
  // ------------------------------------------------------------------------------------------------------------------
  // Two independent clocks. All clock periods are even integers of ns, wclk edges sit on integer times, rclk edges on
  // half-integer times (so the two rising edges NEVER coincide, min. separation 0.5 ns), input changes are 2 ns after the
  // own rising edge, and all comparisons are done at times k+0.25 ns - i.e. never at the same instant as any clock edge or
  // input change, whatever the coding style (blocking/non-blocking) of the design under test.
  // ------------------------------------------------------------------------------------------------------------------
  real tw = 10.0, tr = 14.0;
  reg  wclk = 0, rclk = 0;
  initial begin wclk = 0; forever #(tw/2.0) wclk = ~wclk; end
  initial begin rclk = 0; #0.5; forever #(tr/2.0) rclk = ~rclk; end

  reg        wrstn = 1, rrstn = 1, winc = 0, rinc = 0;
  reg  [7:0] wdata = 0;

  // configuration 1: default parameters (WIDTH=8, DEPTH=16)
  wire       wfull_ref, rempty_ref, wfull_dut, rempty_dut;
  wire [7:0] rdata_ref, rdata_dut;
  RefModule u_ref (.wclk(wclk), .rclk(rclk), .wrstn(wrstn), .rrstn(rrstn), .winc(winc), .rinc(rinc), .wdata(wdata),
                   .wfull(wfull_ref), .rempty(rempty_ref), .rdata(rdata_ref));
  TopModule u_dut (.wclk(wclk), .rclk(rclk), .wrstn(wrstn), .rrstn(rrstn), .winc(winc), .rinc(rinc), .wdata(wdata),
                   .wfull(wfull_dut), .rempty(rempty_dut), .rdata(rdata_dut));
  // configuration 2: WIDTH=5, DEPTH=8 (the prompt says width and depth are parameters)
  wire       wfull_ref2, rempty_ref2, wfull_dut2, rempty_dut2;
  wire [4:0] rdata_ref2, rdata_dut2;
  RefModule #(.WIDTH(5), .DEPTH(8)) u_ref2 (.wclk(wclk), .rclk(rclk), .wrstn(wrstn), .rrstn(rrstn), .winc(winc), .rinc(rinc), .wdata(wdata[4:0]),
                   .wfull(wfull_ref2), .rempty(rempty_ref2), .rdata(rdata_ref2));
  TopModule #(.WIDTH(5), .DEPTH(8)) u_dut2 (.wclk(wclk), .rclk(rclk), .wrstn(wrstn), .rrstn(rrstn), .winc(winc), .rinc(rinc), .wdata(wdata[4:0]),
                   .wfull(wfull_dut2), .rempty(rempty_dut2), .rdata(rdata_dut2));

  // ref bits that are X/Z are don't-care; X/Z in the DUT where the ref is known is a mismatch
  function automatic bit mism(input [7:0] r, input [7:0] d);
    begin
      mism = 0;
      if ((^r) !== 1'bx) mism = (r !== d);
      else
        for (int i = 0; i < 8; i++)
          if (r[i] !== 1'bx && r[i] !== 1'bz && r[i] !== d[i]) mism = 1;
    end
  endfunction

  // "dirty" = exactly one of the two resets was asserted while the FIFO was running (the other domain still running):
  // the resulting half-reset state is design specific, so while dirty only the flag of the domain that IS in reset is compared
  // (wfull while wrstn is low, rempty while rrstn is low); everything is compared again once both resets are low at the same time.
  reg dirty = 0, prev_both_high = 1;
  always @(wrstn or rrstn) begin
    if (wrstn === 1'b0 && rrstn === 1'b0) dirty = 0;
    else if (!(wrstn === 1'b1 && rrstn === 1'b1) && prev_both_high) dirty = 1;
    prev_both_high = (wrstn === 1'b1 && rrstn === 1'b1);
  end

  integer errors = 0, samples = 0;
  reg chk_en = 0;
  reg bad;
  task automatic compare;
    if (chk_en) begin
      samples++;
      bad = 0;
      if (!dirty) begin
        bad = mism({7'b0, wfull_ref}, {7'b0, wfull_dut}) || mism({7'b0, rempty_ref}, {7'b0, rempty_dut}) || mism(rdata_ref, rdata_dut) ||
              mism({7'b0, wfull_ref2}, {7'b0, wfull_dut2}) || mism({7'b0, rempty_ref2}, {7'b0, rempty_dut2}) || mism({3'b0, rdata_ref2}, {3'b0, rdata_dut2});
      end else begin
        if (wrstn === 1'b0) bad = bad || mism({7'b0, wfull_ref}, {7'b0, wfull_dut}) || mism({7'b0, wfull_ref2}, {7'b0, wfull_dut2});
        if (rrstn === 1'b0) bad = bad || mism({7'b0, rempty_ref}, {7'b0, rempty_dut}) || mism({7'b0, rempty_ref2}, {7'b0, rempty_dut2});
      end
      if (bad) begin
        errors++;
        if (errors <= 10)
          $display("MISMATCH t=%0t dirty=%b wrstn=%b rrstn=%b winc=%b rinc=%b | cfg1 full ref=%b dut=%b empty ref=%b dut=%b rdata ref=%h dut=%h | cfg2 full ref=%b dut=%b empty ref=%b dut=%b rdata ref=%h dut=%h",
                   $time, dirty, wrstn, rrstn, winc, rinc, wfull_ref, wfull_dut, rempty_ref, rempty_dut, rdata_ref, rdata_dut, wfull_ref2, wfull_dut2, rempty_ref2, rempty_dut2, rdata_ref2, rdata_dut2);
      end
    end
  endtask

  // sampler: every 1 ns at time k+0.25 (all clock edges / input changes are on the 0.5 ns grid, control changes at k+0.35)
  event ev_tick;
  initial begin
    #0.25;
    forever begin compare; -> ev_tick; #1; end
  end

  // coverage information
  integer cov_full = 0, cov_empty = 0, cov_wblk = 0, cov_rblk = 0, cov_wacc = 0, cov_racc = 0, cov_fedge = 0, cov_eedge = 0;
  always @(posedge wclk) if (chk_en && wrstn && rrstn) begin
    if (wfull_ref === 1'b1) cov_full++;
    if (winc && wfull_ref === 1'b1) cov_wblk++;
    if (winc && wfull_ref === 1'b0) cov_wacc++;
  end
  always @(posedge rclk) if (chk_en && wrstn && rrstn) begin
    if (rempty_ref === 1'b1) cov_empty++;
    if (rinc && rempty_ref === 1'b1) cov_rblk++;
    if (rinc && rempty_ref === 1'b0) cov_racc++;
  end
  always @(wfull_ref)  if (chk_en && wrstn && rrstn) cov_fedge++;
  always @(rempty_ref) if (chk_en && wrstn && rrstn) cov_eedge++;

  // ---------------- stimulus ----------------
  integer pw = 0, pr = 0;            // write / read attempt probability in percent
  reg quiet = 1, noise_en = 0;       // quiet: no write/read attempts (except inside noise windows during reset)
  always @(posedge wclk) begin
    #2;
    winc  = (quiet && !noise_en) ? 1'b0 : (($urandom % 100) < pw);
    wdata = $urandom;
  end
  always @(posedge rclk) begin
    #2;
    rinc = (quiet && !noise_en) ? 1'b0 : (($urandom % 100) < pr);
  end

  // wait n ns, ending at a time k+0.35 (no clock edge / input change / sample ever happens at that instant)
  task automatic tick(input integer n);
    begin
      repeat (n) @(ev_tick);
      #0.1;
    end
  endtask
  task automatic setp(input integer w, input integer r);
    begin pw = w; pr = r; end
  endtask
  integer SL;                                     // period of the slower clock (ns)
  task automatic setcfg(input integer w, input integer r);
    begin tw = w; tr = r; SL = (w > r) ? w : r; end
  endtask
  task automatic cycles_w(input integer n); tick(n * $rtoi(tw)); endtask
  task automatic cycles_r(input integer n); tick(n * $rtoi(tr)); endtask
  task automatic cycles_s(input integer n); tick(n * SL); endtask

  // Reset both domains.  a_ord/r_ord: 0 = write domain first, 1 = read domain first, 2 = both (each at its own next edge+2)
  // for assertion / release.  Each reset change happens 2 ns after a rising edge of its own clock.
  task automatic do_reset(input integer a_ord, input integer r_ord, input integer hold, input integer noise);
    begin
      quiet = 1; noise_en = 0;
      tick(SL + 6);                               // let the last write/read attempts drain
      case (a_ord)
        0: begin @(posedge wclk); #2; wrstn = 0; tick(SL / 2 + 3); @(posedge rclk); #2; rrstn = 0; end
        1: begin @(posedge rclk); #2; rrstn = 0; tick(SL / 2 + 3); @(posedge wclk); #2; wrstn = 0; end
        default: begin
          fork
            begin @(posedge wclk); #2; wrstn = 0; end
            begin @(posedge rclk); #2; rrstn = 0; end
          join
        end
      endcase
      tick(2 * SL);
      if (noise) begin                            // write/read attempts while both resets are low (must be ignored)
        noise_en = 1; pw = 70; pr = 70;
        cycles_s(2);
        noise_en = 0;
        tick(SL + 4);
      end
      cycles_s(hold);
      case (r_ord)
        0: begin @(posedge wclk); #2; wrstn = 1; tick(SL + 3); @(posedge rclk); #2; rrstn = 1; end
        1: begin @(posedge rclk); #2; rrstn = 1; tick(SL + 3); @(posedge wclk); #2; wrstn = 1; end
        default: begin
          fork
            begin @(posedge wclk); #2; wrstn = 1; end
            begin @(posedge rclk); #2; rrstn = 1; end
          join
        end
      endcase
      tick(1);
      cycles_s(6);                                // cool-down, still no operations
      quiet = 0;
    end
  endtask

  integer cfg_w [0:11];
  integer cfg_r [0:11];
  integer mix_w [0:11];
  integer mix_r [0:11];
  integer ci, k, n, kk;

  initial begin
    cfg_w[0]=10; cfg_r[0]=14;   cfg_w[1]=14; cfg_r[1]=10;   cfg_w[2]=10; cfg_r[2]=10;   cfg_w[3]=8;  cfg_r[3]=24;
    cfg_w[4]=24; cfg_r[4]=8;    cfg_w[5]=12; cfg_r[5]=10;   cfg_w[6]=10; cfg_r[6]=16;   cfg_w[7]=16; cfg_r[7]=10;
    cfg_w[8]=10; cfg_r[8]=20;   cfg_w[9]=20; cfg_r[9]=10;   cfg_w[10]=10; cfg_r[10]=10; cfg_w[11]=8;  cfg_r[11]=8;
    mix_w[0]=90; mix_r[0]=30;   mix_w[1]=30; mix_r[1]=90;   mix_w[2]=50; mix_r[2]=50;   mix_w[3]=70; mix_r[3]=70;
    mix_w[4]=100; mix_r[4]=100; mix_w[5]=60; mix_r[5]=40;   mix_w[6]=40; mix_r[6]=60;   mix_w[7]=15; mix_r[7]=15;
    mix_w[8]=95; mix_r[8]=70;   mix_w[9]=70; mix_r[9]=95;   mix_w[10]=100; mix_r[10]=60; mix_w[11]=60; mix_r[11]=100;

    setcfg(10, 14);
    @(ev_tick); #0.1;
    quiet = 1;
    tick(50);
    // very first reset: both domains together (state before is X)
    @(posedge wclk); #2; wrstn = 0;
    @(posedge rclk); #2; rrstn = 0;
    tick(3);
    chk_en = 1;                                   // outputs must be in the reset state from now on
    tick(60);
    @(posedge wclk); #2; wrstn = 1;
    @(posedge rclk); #2; rrstn = 1;
    tick(1);
    cycles_s(6);
    quiet = 0;

    for (ci = 0; ci < 12; ci++) begin
      tick(1);
      setcfg(cfg_w[ci], cfg_r[ci]);
      do_reset(ci % 3, (ci / 3) % 3, 2 + (ci % 4), ci % 2);

      // --- sparse single events starting from an empty FIFO: every flag transition happens in isolation ---
      setp(5, 5);   cycles_s(120);
      setp(12, 4);  cycles_s(80);
      setp(4, 12);  cycles_s(80);

      // --- fill (extra attempts while full are blocked), sparse activity near full, drain (extra attempts while empty) ---
      setp(100, 0); cycles_w(16 + 12); cycles_w(12);
      setp(0, 0);   cycles_s(6);
      setp(6, 6);   cycles_s(100);                // starts at full: reads free a slot, writes refill it
      setp(0, 0);   cycles_s(4);
      setp(0, 100); cycles_r(16 + 12); cycles_r(12);
      setp(0, 0);   cycles_s(6);
      setp(100, 0); cycles_w(8); setp(0, 100); cycles_r(8 + 4);       // partial fill / drain (also 5-bit config 2 full)
      setp(0, 0);   cycles_s(6);

      // --- mixed probabilities (hovering around full / empty / the middle) ---
      for (k = 0; k < 6; k++) begin
        kk = (ci + 2 * k) % 12;
        setp(mix_w[kk], mix_r[kk]); cycles_s(70);
      end

      // --- random bursts ---
      for (k = 0; k < 20; k++) begin
        case ($urandom % 6)
          0: setp(100, 0);
          1: setp(0, 100);
          2: setp(100, 100);
          3: setp(0, 0);
          4: setp(50, 50);
          default: setp($urandom % 101, $urandom % 101);
        endcase
        cycles_s(2 + ($urandom % 18));
      end

      // --- resets in the middle of operation: when full, when half full, when empty, while both busy ---
      setp(100, 0);  cycles_w(40);
      do_reset((ci + 1) % 3, (ci + 2) % 3, 3, (ci / 2) % 2);
      setp(80, 25);  cycles_s(30);
      do_reset((ci + 2) % 3, ci % 3, 2, 1);
      setp(40, 80);  cycles_s(30);
      setp(0, 0);    cycles_s(8);
      do_reset(ci % 3, (ci + 1) % 3, 4, 0);
      setp(100, 100); cycles_s(30);
      setp(30, 30);  cycles_s(6);
      do_reset(2, 2, 2, 1);                       // short reset in the middle of heavy traffic
      setp(90, 90);  cycles_s(50);
    end
    setp(0, 0); cycles_s(10);
    $display("coverage: full_w_cycles=%0d empty_r_cycles=%0d wblocked=%0d rblocked=%0d wacc=%0d racc=%0d wfull_edges=%0d rempty_edges=%0d",
             cov_full, cov_empty, cov_wblk, cov_rblk, cov_wacc, cov_racc, cov_fedge, cov_eedge);
    $finish;
  end

  final $display("Mismatches: %0d in %0d samples", errors, samples);

  // watchdog (the stimulus never waits on the DUT, so this must never fire)
  initial begin #50_000_000; $display("TIMEOUT"); $finish; end
endmodule
