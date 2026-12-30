// Testbench: asynchronous FIFO (WIDTH=8, DEPTH=16, default parameters)
//
// The harness (this file) supplies the provided dual_port_RAM module: the candidate must not define it.
// Checking strategy (scoreboard, independent of the exact flag micro-architecture):
//   * accepted writes / reads are derived from the DUT's own flags (spec: write iff winc&&!wfull, read iff rinc&&!rempty)
//   * rdata must equal the oldest entry after every accepted read edge and must hold in between (after the first read since reset)
//   * wfull must be 1 exactly when the FIFO looks full to the write domain: "right after the wclk edge that writes the last free entry",
//     and it may release only after the read pointer has crossed the 2-flop synchroniser. Earliest legal release: combinational compare
//     of the synchronised pointer; latest legal release: pointer first registered once more in its own domain ("one edge of its own
//     clock plus two edges of the other clock") and/or flag registered once more. Anything in between is accepted; same for rempty.
//     rdata is not defined after a refused read (rinc while rempty) until the next accepted read.
//   * during reset (async, both domains): wfull=0, rempty=1 immediately.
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
  localparam WIDTH = 8;
  localparam DEPTH = 16;

  integer errors = 0;
  integer samples = 0;
  integer errs_wfull = 0, errs_rempty = 0, errs_rdata = 0, errs_rst = 0;
  integer first_err_time = -1;

  reg wclk = 0, rclk = 0;
  reg wrstn = 1, rrstn = 1;
  reg winc = 0, rinc = 0;
  reg [WIDTH-1:0] wdata = 0;
  reg winc_r = 0, rinc_r = 0;           // inputs of the reference model: only operations the DUT accepted

  wire wfull_d, rempty_d, wfull_r, rempty_r;
  wire [WIDTH-1:0] rdata_d, rdata_r;

  RefModule good1 (.wclk(wclk), .rclk(rclk), .wrstn(wrstn), .rrstn(rrstn),
                   .winc(winc_r), .rinc(rinc_r), .wdata(wdata),
                   .wfull(wfull_r), .rempty(rempty_r), .rdata(rdata_r));

  TopModule top_module1 (.wclk(wclk), .rclk(rclk), .wrstn(wrstn), .rrstn(rrstn),
                         .winc(winc), .rinc(rinc), .wdata(wdata),
                         .wfull(wfull_d), .rempty(rempty_d), .rdata(rdata_d));

  // ---------------------------------------------------------------- clocks
  // wclk posedges at odd times, rclk posedges at even times (all periods even): they never coincide.
  integer whalf = 5, rhalf = 7;
  integer next_wpos = 5, next_rpos = 2;
  integer last_wpos = -100, last_rpos = -100;

  integer wh_cur, rh_cur;           // half period latched at every rising edge (keeps all periods even)
  initial begin
    #5;
    forever begin
      wh_cur = whalf;
      wclk = 1; last_wpos = $time; next_wpos = $time + 2*wh_cur;
      #(wh_cur);
      wclk = 0; next_wpos = $time + wh_cur;
      #(wh_cur);
    end
  end
  initial begin
    #2;
    forever begin
      rh_cur = rhalf;
      rclk = 1; last_rpos = $time; next_rpos = $time + 2*rh_cur;
      #(rh_cur);
      rclk = 0; next_rpos = $time + rh_cur;
      #(rh_cur);
    end
  end

  // ---------------------------------------------------------------- model state
  reg in_rst = 1;                       // model considers the FIFO in reset
  integer wcnt = 0, rcnt = 0;           // accepted writes / reads since reset
  integer rc0 = 0, rc1 = 0, rc2 = 0;    // rcnt as seen at the last 3 wclk edges
  integer wc0 = 0, wc1 = 0, wc2 = 0;    // wcnt as seen at the last 3 rclk edges
  // variant with a registered Gray pointer (one extra edge of the pointer's own clock before the synchroniser): *gc = count held by that register
  integer wgc = 0, rgc = 0;
  integer rcb0 = 0, rcb1 = 0, rcb2 = 0, wcb0 = 0, wcb1 = 0, wcb2 = 0;
  reg [WIDTH-1:0] q [$];
  reg [WIDTH-1:0] exp_last;
  reg rd_valid = 0;
  integer last_rst_chg = -10;
  reg wfull_s = 0, rempty_s = 1;        // flag snapshots (flags only change right after the own posedge)

  task note_error(input [255:0] what);
    begin
      errors = errors + 1;
      if (first_err_time < 0) first_err_time = $time;
      if (errors <= 12)
        $display("MISMATCH t=%0t %0s: wfull=%b rempty=%b rdata=%h | wcnt=%0d rcnt=%0d rc1=%0d rc2=%0d wc1=%0d wc2=%0d expq=%0d exp_last=%h",
                 $time, what, wfull_d, rempty_d, rdata_d, wcnt, rcnt, rc1, rc2, wc1, wc2, q.size(), exp_last);
    end
  endtask

  task check_wfull;
    reg e_new, e_old;
    begin
      e_new = ((wcnt - rc1) >= DEPTH);        // earliest legal release: combinational compare of the 2-flop synchronised pointer
      e_old = ((wcnt - rcb2) >= DEPTH);       // latest legal release: registered Gray pointer + 2-flop sync + registered flag
      if ($time != last_rst_chg) samples = samples + 1;
      if ($time != last_rst_chg && !((wfull_d === e_new) || (wfull_d === e_old))) begin
        errs_wfull = errs_wfull + 1; note_error("wfull");
      end
    end
  endtask

  task check_rempty;
    reg e_new, e_old;
    begin
      e_new = (rcnt >= wc1);
      e_old = (rcnt >= wcb2);
      if ($time != last_rst_chg) samples = samples + 1;
      if ($time != last_rst_chg && !((rempty_d === e_new) || (rempty_d === e_old))) begin
        errs_rempty = errs_rempty + 1; note_error("rempty");
      end
    end
  endtask

  task check_rdata;
    begin
      if (rd_valid && $time != last_rst_chg) begin
        samples = samples + 1;
        if (rdata_d !== exp_last || rdata_d !== rdata_r) begin
          errs_rdata = errs_rdata + 1; note_error("rdata");
        end
      end
    end
  endtask

  // ---------------------------------------------------------------- write-domain monitor
  always @(posedge wclk) begin
    if (!in_rst) begin
      wgc = wcnt;
      if (winc && !wfull_s) begin
        wcnt = wcnt + 1;
        q.push_back(wdata);
      end
      rc2 = rc1; rc1 = rc0; rc0 = rcnt;
      rcb2 = rcb1; rcb1 = rcb0; rcb0 = rgc;
    end
  end
  always @(negedge wclk) begin
    wfull_s = wfull_d;
    check_wfull;
    #(next_wpos - $time - 1);      // just before the next edge: flags must not have moved
    check_wfull;
  end

  // ---------------------------------------------------------------- read-domain monitor
  always @(posedge rclk) begin
    if (!in_rst) begin
      rgc = rcnt;
      if (rinc && !rempty_s) begin
        rcnt = rcnt + 1;
        if (q.size() > 0) exp_last = q.pop_front();
        else exp_last = {WIDTH{1'bx}};
        rd_valid = 1;
      end else if (rinc) begin
        rd_valid = 0;        // refused read (FIFO empty): rdata is not defined until the next accepted read
      end
      wc2 = wc1; wc1 = wc0; wc0 = wcnt;
      wcb2 = wcb1; wcb1 = wcb0; wcb0 = wgc;
    end
  end
  always @(negedge rclk) begin
    rempty_s = rempty_d;
    check_rempty;
    check_rdata;
    #(next_rpos - $time - 1);
    check_rempty;
    check_rdata;
  end

  // ---------------------------------------------------------------- stimulus drivers
  integer wprob = 0, rprob = 0;     // percent probability of winc / rinc per cycle
  always @(negedge wclk) begin
    #1;
    winc = (($urandom % 100) < wprob);
    wdata = $urandom;
    winc_r = winc && (wfull_d === 1'b0);
  end
  always @(negedge rclk) begin
    #1;
    rinc = (($urandom % 100) < rprob);
    rinc_r = rinc && (rempty_d === 1'b0);
  end

  // ---------------------------------------------------------------- control
  task wait_safe(input integer margin);   // wait until no posedge of either clock is at now or within `margin` after now
    begin
      while (!((($time - last_wpos) >= 1) && (($time - last_rpos) >= 1) &&
               ((next_wpos - $time) > margin) && ((next_rpos - $time) > margin))) #1;
    end
  endtask

  task clear_model;
    begin
      wcnt = 0; rcnt = 0; rc0 = 0; rc1 = 0; rc2 = 0; wc0 = 0; wc1 = 0; wc2 = 0;
      wgc = 0; rgc = 0; rcb0 = 0; rcb1 = 0; rcb2 = 0; wcb0 = 0; wcb1 = 0; wcb2 = 0;
      q = {}; rd_valid = 0; wfull_s = 0; rempty_s = 1;
    end
  endtask

  task check_in_reset;     // asynchronous reset must act immediately
    begin
      samples = samples + 1;
      if (wfull_d !== 1'b0 || rempty_d !== 1'b1) begin
        errs_rst = errs_rst + 1; note_error("reset-flags");
      end
    end
  endtask

  // hold both resets low for `hold` time units (asynchronously, away from clock edges)
  task do_reset(input integer hold);
    begin
      wait_safe(2);
      in_rst = 1; last_rst_chg = $time;
      wrstn = 0; rrstn = 0;
      clear_model;
      #1; check_in_reset;
      #(hold);
      check_in_reset;
      wait_safe(2);
      wrstn = 1; rrstn = 1; in_rst = 0; last_rst_chg = $time;
      #1;
    end
  endtask

  task phase(input integer wp, input integer rp, input integer cycles);   // cycles of the slower clock
    integer slow;
    begin
      wprob = wp; rprob = rp;
      slow = (whalf > rhalf) ? whalf : rhalf;
      #(cycles * 2 * slow);
    end
  endtask

  task run_config(input integer wh, input integer rh);
    integer k;
    begin
      whalf = wh; rhalf = rh;
      phase(0, 0, 3);
      do_reset(8 * 2 * ((wh > rh) ? wh : rh) + 1);
      phase(0, 0, 4);
      phase(0, 100, 12);        // read attempts on an empty FIFO
      phase(100, 0, 40);        // fill, keep writing into the full FIFO
      phase(0, 0, 20);
      phase(0, 100, 40);        // drain, keep reading from the empty FIFO
      phase(0, 0, 20);
      phase(100, 100, 60);
      phase(50, 50, 200);
      phase(90, 30, 200);
      phase(30, 90, 200);
      phase(100, 100, 100);
      phase(70, 70, 200);
      phase(60, 55, 250);
      phase(55, 60, 250);
      phase(100, 15, 150);
      phase(15, 100, 150);
      for (k = 0; k < 6; k = k + 1) begin
        phase(100, 0, 20 + 3*k);
        phase(0, 100, 20 + 3*k);
      end
      // asynchronous reset while the FIFO is full
      phase(100, 0, 40);
      do_reset(3 * 2 * ((wh > rh) ? wh : rh) + 1);
      phase(80, 40, 120);
      // asynchronous reset while partially filled and busy
      do_reset(2 * ((wh > rh) ? wh : rh) + 3);
      phase(40, 80, 120);
      // short reset glitch that does not span any clock edge
      phase(100, 0, 6);
      wait_safe(4);
      in_rst = 1; last_rst_chg = $time; wrstn = 0; rrstn = 0; clear_model;
      #1; check_in_reset;
      #1;
      wrstn = 1; rrstn = 1; in_rst = 0; last_rst_chg = $time;
      #1;
      phase(100, 100, 60);
      phase(50, 50, 200);
      phase(0, 100, 30);
      phase(100, 0, 40);
      phase(0, 100, 40);
      phase(0, 0, 10);
    end
  endtask

  initial begin
    wrstn = 1; rrstn = 1; in_rst = 1;
    #1 wrstn = 0; rrstn = 0;                 // real falling edge after time 0
    #6;
    run_config(5, 7);
    run_config(7, 5);
    run_config(3, 11);
    run_config(11, 3);
    run_config(5, 5);
    run_config(6, 4);
    run_config(4, 9);
    $finish;
  end

  final begin
    $display("Hint: wfull mismatches %0d, rempty mismatches %0d, rdata mismatches %0d, reset-flag mismatches %0d (first at %0d)",
             errs_wfull, errs_rempty, errs_rdata, errs_rst, first_err_time);
    $display("Mismatches: %1d in %1d samples", errors, samples);
  end

  initial begin
    #200000000;
    $display("TIMEOUT");
    $finish;
  end
endmodule
