`timescale 1 ps/1 ps
`define OK 12
`define INCORRECT 13

// Timing grid: wclk edges fall on multiples of 8 ps, rclk edges on 4 mod 8 ps
// (half periods are multiples of 8), so the two clocks never have an edge at
// the same time. Outputs are compared 2 ps before every edge of either clock;
// asynchronous resets change at odd times.
module stimulus_gen (
    input wclk,
    input rclk,
    output logic       wrstn,
    output logic       rrstn,
    output logic       winc,
    output logic       rinc,
    output logic [7:0] wdata,
    output int         hw,      // wclk half period (ps)
    output int         hr       // rclk half period (ps)
);
    int pw, pr;            // write / read probabilities in percent

    // write side: drives winc / wdata at rising wclk edges
    initial begin
        winc <= 1'b0; wdata <= 8'd0;
        forever begin
            @(posedge wclk);
            winc  <= ($urandom % 100 < pw);
            wdata <= $urandom;
        end
    end

    // read side: drives rinc at rising rclk edges
    initial begin
        rinc <= 1'b0;
        forever begin
            @(posedge rclk);
            rinc <= ($urandom % 100 < pr);
        end
    end

    task automatic phase(input int nw_cycles, input int half_w, input int half_r, input int p_w, input int p_r);
        hw = half_w; hr = half_r; pw = p_w; pr = p_r;
        repeat (nw_cycles) @(posedge wclk);
    endtask

    initial begin
        hw = 40; hr = 56; pw = 0; pr = 0;
        wrstn <= 1'b0; rrstn <= 1'b0;      // non-blocking: seen by every always block
        repeat (4) @(posedge rclk);
        @(posedge wclk);
        #3 wrstn = 1'b1; rrstn = 1'b1;
        phase(4,   40, 56,   0,   0);
        phase(30,  40, 56, 100,   0);   // fill past full
        phase(6,   40, 56, 100, 100);
        phase(30,  40, 56,   0, 100);   // drain past empty
        phase(8,   40, 56, 100, 100);
        phase(40,  40, 56,   0, 100);
        phase(300, 40, 56,  50,  50);
        phase(200, 16, 104, 60,  90);   // fast writer, slow reader
        phase(100, 16, 104, 10, 100);
        phase(40,  104, 16, 100,  0);   // slow writer, fast reader
        phase(80,  104, 16, 100, 60);
        phase(60,  104, 16,  30, 100);
        phase(200, 40, 40,  50,  50);   // equal frequencies, offset phase
        phase(100, 24, 32,  80,  70);
        phase(100, 24, 32,  40, 100);
        phase(30,  48, 40, 100,  10);
        // asynchronous reset of both domains with data stored
        @(posedge wclk);
        #3 wrstn = 1'b0; rrstn = 1'b0;
        phase(5,   48, 40, 100, 100);
        @(posedge rclk);
        #3 wrstn = 1'b1; rrstn = 1'b1;
        phase(300, 32, 56,  60,  60);
        phase(100, 56, 32,  90,  40);
        phase(40,  40, 48,   0, 100);
        #1 $finish;
    end
endmodule

module tb();

    typedef struct packed {
        int errors;
        int errortime;
        int errors_wfull;
        int errortime_wfull;
        int errors_rempty;
        int errortime_rempty;
        int errors_rdata;
        int errortime_rdata;

        int clocks;
    } stats;

    stats stats1;

    int hw, hr;
    reg wclk = 0;
    reg rclk = 0;
    reg sample_tick = 0;

    initial begin
        #8;   // wclk edges at 0 mod 8
        forever begin
            #(hw - 2) sample_tick = ~sample_tick;
            #2 wclk = ~wclk;
        end
    end
    initial begin
        #12;  // rclk edges at 4 mod 8
        forever begin
            #(hr - 2) sample_tick = ~sample_tick;
            #2 rclk = ~rclk;
        end
    end

    logic       wrstn, rrstn, winc, rinc;
    logic [7:0] wdata;
    logic       wfull_ref, wfull_dut, rempty_ref, rempty_dut;
    logic [7:0] rdata_ref, rdata_dut;

    wire match_wfull  = (wfull_ref  === (wfull_ref  ^ wfull_dut  ^ wfull_ref));
    wire match_rempty = (rempty_ref === (rempty_ref ^ rempty_dut ^ rempty_ref));
    wire match_rdata  = (rdata_ref  === (rdata_ref  ^ rdata_dut  ^ rdata_ref));
    wire tb_match = match_wfull & match_rempty & match_rdata;
    wire tb_mismatch = ~tb_match;

    stimulus_gen stim1 (
        .wclk, .rclk, .wrstn, .rrstn, .winc, .rinc, .wdata, .hw, .hr );

    RefModule good1 (
        .wclk, .rclk, .wrstn, .rrstn, .winc, .rinc, .wdata,
        .wfull(wfull_ref), .rempty(rempty_ref), .rdata(rdata_ref) );

    TopModule top_module1 (
        .wclk, .rclk, .wrstn, .rrstn, .winc, .rinc, .wdata,
        .wfull(wfull_dut), .rempty(rempty_dut), .rdata(rdata_dut) );

    always @(sample_tick) begin
        stats1.clocks++;
        if (!tb_match) begin
            if (stats1.errors == 0) stats1.errortime = $time;
            stats1.errors++;
        end
        if (!match_wfull) begin
            if (stats1.errors_wfull == 0) stats1.errortime_wfull = $time;
            stats1.errors_wfull = stats1.errors_wfull + 1'b1;
        end
        if (!match_rempty) begin
            if (stats1.errors_rempty == 0) stats1.errortime_rempty = $time;
            stats1.errors_rempty = stats1.errors_rempty + 1'b1;
        end
        if (!match_rdata) begin
            if (stats1.errors_rdata == 0) stats1.errortime_rdata = $time;
            stats1.errors_rdata = stats1.errors_rdata + 1'b1;
        end
    end

    final begin
        if (stats1.errors_wfull) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "wfull", stats1.errors_wfull, stats1.errortime_wfull);
        else $display("Hint: Output '%s' has no mismatches.", "wfull");
        if (stats1.errors_rempty) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "rempty", stats1.errors_rempty, stats1.errortime_rempty);
        else $display("Hint: Output '%s' has no mismatches.", "rempty");
        if (stats1.errors_rdata) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "rdata", stats1.errors_rdata, stats1.errortime_rdata);
        else $display("Hint: Output '%s' has no mismatches.", "rdata");

        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", stats1.errors, stats1.clocks);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", stats1.errors, stats1.clocks);
    end

    // add timeout
    initial begin
        #5000000
        $display("TIMEOUT");
        $finish();
    end

endmodule
