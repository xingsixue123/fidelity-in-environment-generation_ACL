`timescale 1ns/1ps
// The provided dual-port RAM (candidates must NOT define it; it is supplied here).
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

// ---------------------------------------------------------------------------------------------------------
// One test case = one RefModule/TopModule pair driven by its own pair of unrelated clocks.
//   wclk posedges at WO+WH+2*WH*k, rclk posedges at RO+RH+2*RH*m (integer ns, never coincident - checked when
//   choosing the parameters).  Write-side inputs change 2 ns after a wclk posedge, read-side inputs 2 ns
//   after an rclk posedge, resets change at x.25 ns, comparison happens at x.5 ns.
// Checks:
//   wfull, rempty : compared at every sample (cycle exact; includes asynchronous reset behaviour and the
//                   synchroniser latency "own edge + two edges of the other clock").
//   rdata         : compared in the rclk cycle after an edge where a read was accepted (rinc && !rempty).
//                   (rdata at other times is not specified: it is the RAM output register.)
// ---------------------------------------------------------------------------------------------------------
module tb_afifo_case #(parameter WH = 5, parameter RH = 7, parameter WO = 0, parameter RO = 1,
                       parameter [31:0] SEED = 32'h12345678, parameter ID = 0);
    reg        wclk = 0, rclk = 0;
    reg        wrstn, rrstn, winc, rinc;
    reg  [7:0] wdata;
    wire       wfull_ref, rempty_ref, wfull_dut, rempty_dut;
    wire [7:0] rdata_ref, rdata_dut;

    initial begin #WO; forever #WH wclk = ~wclk; end
    initial begin #RO; forever #RH rclk = ~rclk; end

    RefModule ref_i (.wclk(wclk), .rclk(rclk), .wrstn(wrstn), .rrstn(rrstn), .winc(winc), .rinc(rinc),
                     .wdata(wdata), .wfull(wfull_ref), .rempty(rempty_ref), .rdata(rdata_ref));
    TopModule dut_i (.wclk(wclk), .rclk(rclk), .wrstn(wrstn), .rrstn(rrstn), .winc(winc), .rinc(rinc),
                     .wdata(wdata), .wfull(wfull_dut), .rempty(rempty_dut), .rdata(rdata_dut));

    integer errors  = 0;
    integer samples = 0;
    reg     chk     = 0;
    reg     done    = 0;
    reg     rwin    = 0;

    always @(posedge rclk) rwin <= rinc && !rempty_ref && rrstn;

    initial begin
        #0.5;
        forever begin
            #1;
            if (chk) begin
                samples = samples + 1;
                if ({wfull_ref, rempty_ref} !== {wfull_dut, rempty_dut}) begin
                    errors = errors + 1;
                    if (errors <= 6)
                        $display("MISMATCH case%0d t=%0t flags: exp wfull=%b rempty=%b got wfull=%b rempty=%b",
                                 ID, $time, wfull_ref, rempty_ref, wfull_dut, rempty_dut);
                end else if (rwin && (rdata_ref !== rdata_dut)) begin
                    errors = errors + 1;
                    if (errors <= 6)
                        $display("MISMATCH case%0d t=%0t rdata: exp %h got %h", ID, $time, rdata_ref, rdata_dut);
                end
            end
        end
    end

    // ---------------- stimulus generators (modes are set by the master process) ----------------
    // 0 idle, 1 always, 2 p=1/2, 3 p=1/8, 4 p=7/8, 5 every 4th cycle, 6 one shot
    integer wmode = 0, rmode = 0;
    reg [31:0] wl = SEED ^ 32'h0000A5A5, rl = SEED ^ 32'h5A5A0000;
    integer wcnt = 0, rcnt = 0;

    always @(posedge wclk) begin
        #2;
        wl = wl ^ (wl << 13); wl = wl ^ (wl >> 17); wl = wl ^ (wl << 5);
        wcnt = wcnt + 1;
        case (wmode)
            0: winc = 0;
            1: winc = 1;
            2: winc = wl[3];
            3: winc = (wl[6:4] == 0);
            4: winc = (wl[6:4] != 0);
            5: winc = (wcnt % 4 == 0);
            default: begin winc = 1; wmode = 0; end
        endcase
        wdata = wl[23:16];
    end

    always @(posedge rclk) begin
        #2;
        rl = rl ^ (rl << 13); rl = rl ^ (rl >> 17); rl = rl ^ (rl << 5);
        rcnt = rcnt + 1;
        case (rmode)
            0: rinc = 0;
            1: rinc = 1;
            2: rinc = rl[3];
            3: rinc = (rl[6:4] == 0);
            4: rinc = (rl[6:4] != 0);
            5: rinc = (rcnt % 4 == 0);
            default: begin rinc = 1; rmode = 0; end
        endcase
    end

    task wcyc(input integer n); begin repeat (n) @(posedge wclk); end endtask
    task rcyc(input integer n); begin repeat (n) @(posedge rclk); end endtask
    task settle; begin wcyc(8); rcyc(8); end endtask

    // asynchronous reset episode of both domains. quiet: stop traffic first. stag>0: wrstn released first
    // (stag ns before rrstn), stag<0: rrstn first, 0: simultaneous. hold: number of wclk periods in reset.
    task reset_ep(input integer quiet, input integer stag, input integer hold);
        begin
            if (quiet) begin wmode = 0; rmode = 0; wcyc(5); rcyc(5); end
            @(posedge wclk); #2.25;
            wrstn = 0; rrstn = 0;
            #3; wmode = 0; rmode = 0;
            #(hold * WH * 2);
            if (stag >= 0) begin wrstn = 1; if (stag > 0) #(stag); rrstn = 1; end
            else           begin rrstn = 1; #(-stag); wrstn = 1; end
            wcyc(6); rcyc(6);
        end
    endtask

    integer i, k, n;
    reg [31:0] ml = SEED ^ 32'hDEADBEEF;
    function integer mrnd(input integer m);
        begin
            ml = ml ^ (ml << 13); ml = ml ^ (ml >> 17); ml = ml ^ (ml << 5);
            mrnd = (ml >> 8) % m;
        end
    endfunction

    initial begin
        wrstn = 1; rrstn = 1; winc = 0; rinc = 0; wdata = 0;
        #3.25; wrstn = 0; rrstn = 0;
        #1 chk = 1;
        wcyc(5); rcyc(5);
        @(posedge wclk); #2.25 wrstn = 1; #(1.0) rrstn = 1;
        settle;

        // read from empty
        rmode = 1; rcyc(12); rmode = 0; rcyc(4);
        // single write, then single read (latency of the empty flag deassertion / assertion)
        wmode = 6; wcyc(3); settle;
        rmode = 6; rcyc(3); settle;
        // write, read in quick succession
        for (i = 0; i < 6; i = i + 1) begin
            wmode = 6; wcyc(2 + i);
            rmode = 6; rcyc(2 + i % 3);
        end
        settle;
        // fill (and keep writing while full), then idle
        wmode = 1; wcyc(45); wmode = 0; settle;
        // single read frees one entry: wfull must drop only after the synchroniser delay; write refilled
        rmode = 6; rcyc(2); wcyc(1); wmode = 6; wcyc(2); rcyc(8);
        wmode = 1; wcyc(6); wmode = 0; settle;
        // drain (and keep reading while empty)
        rmode = 1; rcyc(45); rmode = 0; settle;
        // fill 15 entries only, then read all
        wmode = 1; wcyc(15); wmode = 0; settle;
        rmode = 1; rcyc(20); rmode = 0; settle;
        // streaming with many rate combinations
        for (k = 0; k < 6; k = k + 1) begin
            case (k)
                0: begin wmode = 2; rmode = 2; end
                1: begin wmode = 4; rmode = 3; end
                2: begin wmode = 3; rmode = 4; end
                3: begin wmode = 1; rmode = 2; end
                4: begin wmode = 2; rmode = 1; end
                default: begin wmode = 1; rmode = 1; end
            endcase
            wcyc(100);
        end
        wmode = 0; rmode = 0; settle;
        // random mode changes
        for (n = 0; n < 32; n = n + 1) begin
            wmode = mrnd(6); rmode = mrnd(6);
            wcyc(12 + mrnd(40));
            if (mrnd(4) == 0) begin wmode = 0; rcyc(30); end
        end
        wmode = 0; rmode = 0; settle;
        rmode = 1; rcyc(40); rmode = 0; settle;

        // reset episodes in all shapes
        for (n = 0; n < 8; n = n + 1) begin
            // build some contents
            wmode = (n % 3 == 0) ? 1 : 2; rmode = (n % 4 == 0) ? 2 : 0;
            wcyc(8 + 4 * n);
            case (n % 4)
                0: reset_ep(1,  0, 4);
                1: reset_ep(1,  9 + n, 5);
                2: reset_ep(0, -(7 + n), 4);
                default: reset_ep(0,  0, 6);
            endcase
            // after reset: empty, then normal operation
            rmode = 1; rcyc(8); rmode = 0;
            wmode = 6; wcyc(2); rcyc(10);
            wmode = 2; rmode = 2; wcyc(50);
            wmode = 1; rmode = 0; wcyc(24);
            wmode = 0; settle;
            rmode = 1; rcyc(30); rmode = 0; settle;
        end
        // short reset pulses (a few ns, possibly no clock edge inside), traffic stopped around them
        for (n = 0; n < 5; n = n + 1) begin
            wmode = 1; rmode = 0; wcyc(6 + n); wmode = 0; settle;
            @(posedge wclk); #(1 + n % 3); #0.25;
            wrstn = 0; rrstn = 0;
            #(2 + n); 
            wrstn = 1; rrstn = 1;
            settle;
            rmode = 1; rcyc(6); rmode = 0;
            wmode = 2; rmode = 2; wcyc(40); wmode = 0; settle; rmode = 1; rcyc(24); rmode = 0; settle;
        end

        // long random stress
        for (n = 0; n < 70; n = n + 1) begin
            wmode = 1 + mrnd(5); rmode = 1 + mrnd(5);
            wcyc(16 + mrnd(50));
        end
        wmode = 0; settle; rmode = 1; rcyc(40); rmode = 0; settle;
        done = 1;
    end
endmodule

module tb;
    tb_afifo_case #(.WH(5),  .RH(7),  .WO(0), .RO(1), .SEED(32'h1357_9BDF), .ID(0)) c0 ();   // wclk 10ns, rclk 14ns
    tb_afifo_case #(.WH(7),  .RH(5),  .WO(1), .RO(0), .SEED(32'h2468_ACE1), .ID(1)) c1 ();   // wclk 14ns, rclk 10ns
    tb_afifo_case #(.WH(3),  .RH(11), .WO(0), .RO(1), .SEED(32'h0F0F_1234), .ID(2)) c2 ();   // fast writer, slow reader
    tb_afifo_case #(.WH(11), .RH(3),  .WO(1), .RO(0), .SEED(32'h7777_ABCD), .ID(3)) c3 ();   // slow writer, fast reader
    tb_afifo_case #(.WH(5),  .RH(5),  .WO(0), .RO(3), .SEED(32'h3141_5926), .ID(4)) c4 ();   // same frequency, 3 ns apart

    wire all_done = c0.done & c1.done & c2.done & c3.done & c4.done;
    initial begin
        wait (all_done);
        #50;
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples",
                   c0.errors + c1.errors + c2.errors + c3.errors + c4.errors,
                   c0.samples + c1.samples + c2.samples + c3.samples + c4.samples);

    initial begin
        #20000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
