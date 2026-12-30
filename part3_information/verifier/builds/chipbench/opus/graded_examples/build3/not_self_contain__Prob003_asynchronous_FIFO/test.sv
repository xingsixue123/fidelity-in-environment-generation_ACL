`timescale 1 ps/1 ps
`default_nettype wire

// Provided module (verbatim from the prompt); the design under test instantiates it.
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

module tb();
    localparam int DEPTH = 16;   // default parameters of TopModule (not overridden)

    int errors = 0, errortime = 0, samples = 0;
    int errors_wfull = 0, errortime_wfull = 0;
    int errors_rempty = 0, errortime_rempty = 0;
    int errors_rdata = 0, errortime_rdata = 0;

    // Clocks: wclk edges only at t = 0 (mod 8), rclk edges only at t = 4 (mod 8);
    // half-periods are multiples of 8, so the two clocks never have coincident edges.
    // Async resets change only at t = 1 or 2 (mod 4); outputs are sampled at t = 3 (mod 4).
    int  whalf = 8, rhalf = 24;
    reg  wclk = 1'b0, rclk = 1'b0;
    initial begin #8; forever begin wclk = ~wclk; #(whalf); end end
    initial begin #4; forever begin rclk = ~rclk; #(rhalf); end end

    logic       wrstn = 1'b1, rrstn = 1'b1;
    logic       winc = 1'b0, rinc = 1'b0;
    logic [7:0] wdata = 8'h00;
    int         pw = 0, pr = 0;          // write / read request probability in percent
    bit         mask_w = 0, mask_r = 0;  // don't-care windows (one domain reset, the other not yet)
    int         nres = 0;

    logic       wfull_ref, rempty_ref, wfull_dut, rempty_dut;
    logic [7:0] rdata_ref, rdata_dut;

    RefModule good1 (
        .wclk(wclk), .rclk(rclk), .wrstn(wrstn), .rrstn(rrstn),
        .winc(winc), .rinc(rinc), .wdata(wdata),
        .wfull(wfull_ref), .rempty(rempty_ref), .rdata(rdata_ref));
    TopModule top_module1 (
        .wclk(wclk), .rclk(rclk), .wrstn(wrstn), .rrstn(rrstn),
        .winc(winc), .rinc(rinc), .wdata(wdata),
        .wfull(wfull_dut), .rempty(rempty_dut), .rdata(rdata_dut));

    // synchronous inputs change right at their own clock edge (nonblocking)
    always @(posedge wclk) begin
        winc  <= ($urandom_range(0, 99) < pw);
        wdata <= 8'($urandom);
    end
    always @(posedge rclk) rinc <= ($urandom_range(0, 99) < pr);

    task automatic to_gap();   // advance to the next t = 1 (mod 4): between edge slots, before the sample
        #((4 - $time % 4) % 4 + 1);
    endtask
    task automatic w_assert();
        wrstn = 1'b0; mask_w = 0;
        if (rrstn) mask_r = 1;   // read domain keeps running against a reset write domain
    endtask
    task automatic r_assert();
        rrstn = 1'b0; mask_r = 0;
        if (wrstn) mask_w = 1;
    endtask
    task automatic wcyc(int n); repeat (n) @(posedge wclk); endtask
    task automatic rcyc(int n); repeat (n) @(posedge rclk); endtask

    // A reset event: both domains are reset with overlapping reset pulses (assertion and
    // release order / spacing vary). While only one domain is in reset, the other
    // domain's outputs are don't-care.
    task automatic reset_event(int kind);
        nres++;
        if (kind >= 3) begin   // very short pulse on both, no clock edge covered
            to_gap(); w_assert(); r_assert();
            #1 wrstn = 1'b1; rrstn = 1'b1;
        end else begin
            case (kind)
                0: begin   // both asserted in the same gap, held over edges
                    to_gap(); w_assert(); #1 r_assert();
                    wcyc($urandom_range(1, 4));
                end
                1: begin   // write domain first, read domain a few rclk edges later
                    to_gap(); w_assert();
                    rcyc($urandom_range(1, 4)); to_gap(); r_assert();
                    rcyc(1);
                end
                default: begin   // read domain first, write domain a few wclk edges later
                    to_gap(); r_assert();
                    wcyc($urandom_range(1, 4)); to_gap(); w_assert();
                    wcyc(1);
                end
            endcase
            // release (order and spacing vary)
            case ($urandom_range(0, 2))
                0: begin to_gap(); wrstn = 1'b1; rcyc($urandom_range(0, 1) ? 1 : DEPTH + 6); to_gap(); rrstn = 1'b1; end
                1: begin to_gap(); rrstn = 1'b1; wcyc($urandom_range(1, 6)); to_gap(); wrstn = 1'b1; end
                default: begin to_gap(); wrstn = 1'b1; #1 rrstn = 1'b1; end
            endcase
        end
    endtask

    // traffic program for one clock ratio
    task automatic ratio_block(int wh, int rh, int with_resets);
        whalf = wh; rhalf = rh;
        // fill to full, then keep writing while full
        pw = 100; pr = 0;   wcyc(DEPTH + 8);
        // occasional reads while writes keep the FIFO near full
        pw = 100; pr = 25;  rcyc(14);
        // drain to empty, then keep reading while empty
        pw = 0;   pr = 100; rcyc(DEPTH + 8);
        // sparse writes into an empty FIFO under read pressure
        pw = 15;  pr = 100; wcyc(40);
        // single write, then idle: rempty deassertion with no other activity
        pw = 0;   pr = 0;   wcyc(2); rcyc(2);
        @(posedge wclk) pw = 100; @(posedge wclk) pw = 0; rcyc(6); pr = 100; rcyc(4);
        // single read from a full FIFO: wfull deassertion with no other activity
        pw = 100; pr = 0;   wcyc(DEPTH + 4); pw = 0; wcyc(2);
        @(posedge rclk) pr = 100; @(posedge rclk) pr = 0; wcyc(6); pw = 100; wcyc(4); pw = 0;
        // random simultaneous traffic with different balances
        pw = 60;  pr = 60;  wcyc(60);
        if (with_resets) reset_event($urandom_range(0, 3));
        pw = 85;  pr = 40;  wcyc(60);
        if (with_resets) reset_event($urandom_range(0, 3));
        pw = 40;  pr = 85;  rcyc(60);
        pw = 100; pr = 100; wcyc(40);
        if (with_resets) reset_event($urandom_range(0, 3));
        pw = 50;  pr = 90;  rcyc(40);
    endtask

    initial begin
        // power-up: outputs undefined until the first reset
        #1 w_assert();
        #1 r_assert();
        wcyc(3);
        to_gap(); rrstn = 1'b1;          // read domain released first
        rcyc(2);
        to_gap(); wrstn = 1'b1;

        ratio_block(8,  24, 0);   // write 3x faster
        ratio_block(24, 8,  0);   // read 3x faster
        ratio_block(16, 16, 1);   // same frequency, quarter-period phase offset
        ratio_block(8,  56, 1);   // write 7x faster
        ratio_block(56, 8,  1);   // read 7x faster
        ratio_block(16, 24, 1);
        ratio_block(24, 16, 1);
        ratio_block(40, 32, 1);
        ratio_block(32, 40, 1);
        ratio_block(8,  8,  1);

        // directed reset scenarios
        whalf = 16; rhalf = 40;
        pw = 100; pr = 0; wcyc(10);
        reset_event(1);                    // write domain first while holding data
        pw = 100; pr = 0; wcyc(DEPTH + 6);
        reset_event(2);                    // read domain first while full
        pw = 70; pr = 70; wcyc(50);
        reset_event(3);                    // short pulse mid-traffic
        pw = 70; pr = 70; wcyc(50);
        // write domain released long before the read domain: fill while reads are held in reset
        to_gap(); r_assert(); #1 w_assert();
        wcyc(2); to_gap(); wrstn = 1'b1;
        pw = 100; pr = 100; wcyc(DEPTH + 10);
        to_gap(); rrstn = 1'b1;
        rcyc(DEPTH + 10);
        // read domain released long before the write domain
        to_gap(); w_assert(); #1 r_assert();
        rcyc(2); to_gap(); rrstn = 1'b1;
        pw = 100; pr = 100; rcyc(10);
        to_gap(); wrstn = 1'b1;
        wcyc(DEPTH + 10);

        // long random run with random clock ratios and random resets
        repeat (40) begin
            whalf = 8 * $urandom_range(1, 7);
            rhalf = 8 * $urandom_range(1, 7);
            pw = $urandom_range(10, 100);
            pr = $urandom_range(10, 100);
            wcyc($urandom_range(20, 80));
            if ($urandom_range(0, 3) == 0) reset_event($urandom_range(0, 3));
        end
        pw = 0; pr = 100; rcyc(DEPTH + 4);
        #1 $finish;
    end

    // sample at t = 3 (mod 4): never on a clock edge or a reset change
    initial begin
        #3;
        forever begin
            samples++;
            if (!mask_w && wfull_ref !== (wfull_ref ^ wfull_dut ^ wfull_ref)) begin
                if (errors_wfull == 0) errortime_wfull = $time;
                errors_wfull++;
            end
            if (!mask_r && rempty_ref !== (rempty_ref ^ rempty_dut ^ rempty_ref)) begin
                if (errors_rempty == 0) errortime_rempty = $time;
                errors_rempty++;
            end
            if (!mask_r && rdata_ref !== (rdata_ref ^ rdata_dut ^ rdata_ref)) begin
                if (errors_rdata == 0) errortime_rdata = $time;
                errors_rdata++;
            end
            if ((!mask_w && wfull_ref !== (wfull_ref ^ wfull_dut ^ wfull_ref)) ||
                (!mask_r && {rempty_ref, rdata_ref} !== ({rempty_ref, rdata_ref} ^ {rempty_dut, rdata_dut} ^ {rempty_ref, rdata_ref}))) begin
                if (errors == 0) errortime = $time;
                errors++;
            end
            #4;
        end
    end

    final begin
        if (errors_wfull) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "wfull", errors_wfull, errortime_wfull);
        else $display("Hint: Output '%s' has no mismatches.", "wfull");
        if (errors_rempty) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "rempty", errors_rempty, errortime_rempty);
        else $display("Hint: Output '%s' has no mismatches.", "rempty");
        if (errors_rdata) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "rdata", errors_rdata, errortime_rdata);
        else $display("Hint: Output '%s' has no mismatches.", "rdata");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #20000000
        $display("TIMEOUT");
        $finish();
    end
endmodule
