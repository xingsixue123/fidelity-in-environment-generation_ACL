`timescale 1ns/1ps
// Provided RAM (the evaluation supplies it; TopModule instantiates it).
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
  localparam W = 8, D = 16;

  // ------------------------------------------------------------ clocks (unrelated, periods change per phase)
  // Two independent generators on a 1 ps grid.  A toggle is nudged by 1 ps when it would fall on exactly the same
  // instant as a toggle of the other clock, so the two clocks never have simultaneous edges.
  real Tw = 10.0, Tr = 14.0;                 // periods in ns
  reg wclk = 0, rclk = 0;
  longint nxt_w = 7000, nxt_r = 12300;       // pending toggle times in ps (first posedges at 7 ns and 12.3 ns)
  longint lst_w = -1, lst_r = -1;            // time of the last toggle
  initial begin : wgen
    longint t_now, t_nx;
    t_now = 0;
    forever begin
      #((nxt_w - t_now) / 1000.0);
      t_now = nxt_w; wclk = ~wclk; lst_w = t_now;
      t_nx = t_now + $rtoi(Tw * 500.0 + 0.5);
      if (t_nx == nxt_r) t_nx = t_nx + 1;
      nxt_w = t_nx;
    end
  end
  initial begin : rgen
    longint t_now, t_nx;
    t_now = 0;
    forever begin
      #((nxt_r - t_now) / 1000.0);
      t_now = nxt_r; rclk = ~rclk; lst_r = t_now;
      t_nx = t_now + $rtoi(Tr * 500.0 + 0.5);
      if (t_nx == nxt_w) t_nx = t_nx + 1;
      nxt_r = t_nx;
    end
  end
  // true if "now" coincides with a toggle of either clock (race-prone instant)
  function automatic bit at_edge(input integer dummy);
    longint t;
    begin
      t = $rtoi($realtime * 1000.0 + 0.5);
      at_edge = (t == nxt_w) || (t == nxt_r) || (t == lst_w) || (t == lst_r);
    end
  endfunction

  // ------------------------------------------------------------ DUT and reference
  reg wrstn = 1, rrstn = 1, winc = 0, rinc = 0;
  reg [W-1:0] wdata = 0;
  wire wfull_r, rempty_r, wfull_d, rempty_d;
  wire [W-1:0] rdata_r, rdata_d;

  RefModule #(.WIDTH(W), .DEPTH(D)) ref_i (.wclk(wclk), .rclk(rclk), .wrstn(wrstn), .rrstn(rrstn),
      .winc(winc), .rinc(rinc), .wdata(wdata), .wfull(wfull_r), .rempty(rempty_r), .rdata(rdata_r));
  TopModule dut_i (.wclk(wclk), .rclk(rclk), .wrstn(wrstn), .rrstn(rrstn),
      .winc(winc), .rinc(rinc), .wdata(wdata), .wfull(wfull_d), .rempty(rempty_d), .rdata(rdata_d));

  // ------------------------------------------------------------ checker
  integer errors = 0, samples = 0;
  reg chk_en = 0;        // comparison enable (after the first reset)
  reg unsettled = 0;     // staggered reset in progress: only the flag of a domain that is in reset is defined
  reg rd_valid = 0;      // rdata is determined: the last read attempt since reset was an accepted one

  task automatic check;
    reg cw, cr, cd, bad;
    begin
      if (chk_en && !at_edge(0)) begin
        cw = 1; cr = 1; cd = rd_valid;
        if (unsettled) begin cw = !wrstn; cr = !rrstn; cd = 0; end
        bad = 0;
        if (cw && (wfull_r  !== wfull_d))  bad = 1;
        if (cr && (rempty_r !== rempty_d)) bad = 1;
        if (cd && (rdata_r  !== rdata_d))  bad = 1;
        samples = samples + 1;
        if (bad) begin
          errors = errors + 1;
          if (errors <= 10)
            $display("ERR t=%0t wfull %b/%b rempty %b/%b rdata %h/%h (cw=%b cr=%b cd=%b)", $time,
                     wfull_r, wfull_d, rempty_r, rempty_d, rdata_r, rdata_d, cw, cr, cd);
        end
      end
    end
  endtask

  // every output is sampled twice per period of EACH clock, well away from that clock's edges
  always @(posedge wclk) begin #(0.37 * Tw) check(); #(0.53 * Tw) check(); end
  always @(posedge rclk) begin #(0.37 * Tr) check(); #(0.53 * Tr) check(); end

  // rdata is defined by an accepted read and held until the next read attempt; a rejected read
  // attempt (FIFO empty) or a reset leaves it open.
  always @(posedge rclk) if (rrstn && rinc) rd_valid = !rempty_r;
  always @(negedge rrstn) rd_valid = 0;

  final $display("Mismatches: %0d in %0d samples", errors, samples);
  initial begin #60000000; $display("TIMEOUT"); $finish; end

  // ------------------------------------------------------------ stimulus drivers (inputs change 0.2 T after the own edge)
  integer pw = 0, pr = 0;          // write / read density in percent
  integer wburst = 0, rburst = 0;  // forced number of consecutive attempts
  reg idle_w = 0, idle_r = 0;      // force the inputs of a domain to 0
  integer wdmode = 0;              // 0: counter data, 1: random data
  reg [W-1:0] wcnt = 8'h5A;

  always @(posedge wclk) begin
    #(0.2 * Tw);
    if (idle_w) winc = 0;
    else if (wburst > 0) begin winc = 1; wburst = wburst - 1; end
    else winc = ($urandom_range(0, 99) < pw);
    wcnt = wcnt + 8'd37;
    wdata = (wdmode == 0) ? wcnt : $urandom;
  end
  always @(posedge rclk) begin
    #(0.2 * Tr);
    if (idle_r) rinc = 0;
    else if (rburst > 0) begin rinc = 1; rburst = rburst - 1; end
    else rinc = ($urandom_range(0, 99) < pr);
  end

  // ------------------------------------------------------------ helpers
  function real mx(input integer dummy);
    begin mx = (Tw > Tr) ? Tw : Tr; end
  endfunction

  task automatic run(input real n, input integer pw_, input integer pr_);   // n slow-clock periods
    begin pw = pw_; pr = pr_; #(n * mx(0)); end
  endtask

  task automatic setclk(input real a, input real b);
    begin Tw = a; Tr = b; end
  endtask

  // k writes, wait, k reads, wait (fractional waits move the flag changes over all clock alignments)
  task automatic probe(input integer k, input real gap1, input real gap2);
    begin
      pw = 0; pr = 0;
      wburst = k;  #((k + gap1) * mx(0));
      rburst = k;  #((k + gap2) * mx(0));
    end
  endtask

  // reset changes are never applied at the very instant of a clock toggle
  task automatic set_rst(input integer w, input integer r);   // 0/1 to change, -1 keeps
    begin
      while (at_edge(0)) #0.001;
      if (w >= 0) wrstn = w[0];
      if (r >= 0) rrstn = r[0];
    end
  endtask

  // Reset event. mode 0: both domains asserted at the same instant, released at the same instant
  //              mode 1: both asserted together, wrstn released first, rrstn 'skew' later
  //              mode 2: both asserted together, rrstn released first
  //              mode 3: staggered assertion (wrstn first), mode 4: staggered (rrstn first)  [flags partly undefined]
  // Traffic is random while both resets are low, idle from before the first release until well after the last.
  task automatic reset_event(input integer mode, input real skew, input real hold);
    real m;
    begin
      m = mx(0);
      begin
        if (mode >= 3) unsettled = 1;
        #(0.13 * m);
        if (mode == 4) begin set_rst(-1, 0); #(skew); set_rst(0, -1); end
        else if (mode == 3) begin set_rst(0, -1); #(skew); set_rst(-1, 0); end
        else set_rst(0, 0);
        #(hold * m);                         // >= 2 edges of both clocks while both are low
        idle_w = 1; idle_r = 1; #(1.6 * m);
        if (mode == 0 || mode == 3 || mode == 4) set_rst(1, 1);
        else if (mode == 1) begin set_rst(1, -1); #(skew); set_rst(-1, 1); end
        else begin set_rst(-1, 1); #(skew); set_rst(1, -1); end
        #(8 * m);                            // settle (a few edges of each clock, pointers cross)
        idle_w = 0; idle_r = 0;
        unsettled = 0;
      end
    end
  endtask

  // one domain only; only used while all pointers are zero (right after a full reset, nothing written or read since):
  // that domain's inputs are active while it is in reset, everything else is idle (also after the release)
  task automatic single_reset(input integer which, input real hold);
    real m;
    begin
      m = mx(0);
      idle_w = (which == 1); idle_r = (which == 0);
      pw = 100; pr = 100;
      #(0.4 * m);
      if (which == 0) set_rst(0, -1); else set_rst(-1, 0);
      #(hold * m);
      idle_w = 1; idle_r = 1; #(1.6 * m);
      if (which == 0) set_rst(1, -1); else set_rst(-1, 1);
      #(6 * m);
      idle_w = 0; idle_r = 0; pw = 0; pr = 0;
    end
  endtask

  // a battery of directed and random traffic for the current clock ratio
  integer q;
  task automatic battery(input integer nrand);
    begin
      run(10, 0, 100);                                      // reads on an empty FIFO
      for (q = 0; q < 12; q = q + 1) probe(1 + (q % 4), $urandom_range(0, 50) / 10.0, $urandom_range(0, 50) / 10.0);
      run(4, 0, 0);
      run(3 + D * 1.0, 100, 0);   run(2, 100, 0);           // fill, overflow attempts
      run(3, 0, 0);
      run(3 + D * 1.0, 0, 100);   run(2, 0, 100);           // drain, underflow attempts
      run(3, 0, 0);
      wdmode = 1;
      run(2 + D * 1.0, 100, 0);   run(4, 100, 20);          // fill again with random data, keep pushing
      run(8, 0, 100); run(3, 100, 100); run(6, 0, 100);
      wdmode = 0;
      for (q = 0; q < nrand; q = q + 1) begin
        case ($urandom_range(0, 11))
          0: run($urandom_range(5, 40), 100, 100);
          1: run($urandom_range(5, 40), 50, 50);
          2: run($urandom_range(5, 40), 100, 50);
          3: run($urandom_range(5, 40), 50, 100);
          4: run($urandom_range(5, 40), 90, 30);
          5: run($urandom_range(5, 40), 30, 90);
          6: run($urandom_range(5, 40), 10, 10);
          7: run($urandom_range(5, 40), 100, 10);
          8: run($urandom_range(5, 40), 10, 100);
          9: run($urandom_range(5, 40), 70, 70);
          10: run($urandom_range(5, 40), $urandom_range(0, 100), $urandom_range(0, 100));
          11: begin wdmode = $urandom_range(0, 1); run($urandom_range(5, 20), 100, 100); end
        endcase
      end
      run(2, 0, 0);
    end
  endtask

  // fill the FIFO (or part of it) and then reset at a random moment
  task automatic fill_then_reset(input integer mode);
    real m;
    begin
      m = mx(0);
      case ($urandom_range(0, 3))
        0: run(D + 6, 100, 0);                     // full
        1: run($urandom_range(2, D), 100, 0);      // partly filled
        2: begin run(D + 4, 100, 0); run($urandom_range(2, 8), 30, 100); end   // some drained
        3: run($urandom_range(5, 30), 70, 60);     // random state
      endcase
      reset_event(mode, $urandom_range(2, 40) / 10.0 * m / 2.0, 3.2 + $urandom_range(0, 20) / 10.0);
    end
  endtask

  // ------------------------------------------------------------ main sequence
  integer i, j, k;
  initial begin
    // power-up: both resets applied, then released together
    #1.0; wrstn = 0; rrstn = 0;
    #29.0; chk_en = 1;
    #30.0; set_rst(1, 1);
    #100.0;
    // reset in a quiet state: one domain at a time (pointers are all zero here)
    run(4, 0, 0);
    single_reset(0, 3.5); run(3, 0, 0);
    single_reset(1, 3.5); run(3, 0, 0);
    single_reset(0, 1.2); single_reset(1, 1.2); run(3, 0, 0);

    // ---- clock ratio batteries (unrelated clocks)
    setclk(10.0, 14.0);   battery(60);
    setclk(14.0, 10.0);   battery(60);     // fast reader, slow writer
    setclk(10.0, 10.3);   battery(40);     // nearly equal frequencies
    setclk(10.3, 10.0);   battery(40);
    setclk(10.0, 37.0);   battery(30);     // very slow reader
    setclk(37.0, 10.0);   battery(30);     // very slow writer
    setclk(10.0, 4.1);    battery(40);     // reader 2.4x faster
    setclk(4.1, 10.0);    battery(40);
    setclk(10.0, 10.0);   battery(30);     // same frequency, fixed phase offset
    setclk(11.0, 7.0);    battery(40);
    setclk(7.7, 12.1);    battery(40);
    setclk(10.0, 10.05);  battery(60);     // slowly drifting relative phase
    setclk(9.93, 10.0);   battery(60);
    setclk(4.0, 41.0);    battery(20);     // 10x ratios
    setclk(41.0, 4.0);    battery(20);

    // ---- reset events in the middle of operation, under various clock ratios
    for (i = 0; i < 120; i = i + 1) begin
      case (i % 6)
        0: setclk(10.0, 14.0);
        1: setclk(14.0, 10.0);
        2: setclk(10.0, 10.3);
        3: setclk(10.0, 37.0 / 2.0);
        4: setclk(8.3, 5.9);
        5: setclk(5.9, 8.3);
      endcase
      fill_then_reset(i % 5);
      case ($urandom_range(0, 3))
        0: run(20, 100, 100);
        1: begin run(16 + 3, 100, 0); run(16 + 3, 0, 100); end
        2: run(30, 60, 40);
        3: begin probe(2, 1.3, 0.7); probe(1, 0.2, 3.1); run(10, 80, 80); end
      endcase
    end
    // single domain resets again, right after a full reset (zero pointers), then traffic
    for (i = 0; i < 12; i = i + 1) begin
      setclk(10.0 + i * 0.7, 14.0 - i * 0.6);
      reset_event(0, 0.0, 3.4);
      single_reset(i % 2, 2.5 + i * 0.1);
      run(30, 80, 70);
    end

    // ---- long random traffic over varying clock ratios
    for (i = 0; i < 40; i = i + 1) begin
      setclk(6.0 + $urandom_range(0, 80) / 10.0, 6.0 + $urandom_range(0, 80) / 10.0);
      battery(30);
      if ($urandom_range(0, 2) == 0) fill_then_reset($urandom_range(0, 4));
    end
    run(5, 0, 0);
    $finish;
  end
endmodule
