`timescale 1 ps/1 ps
`default_nettype wire

module tb();

    reg wclk = 1'b0;
    reg rclk = 1'b0;

    logic wrstn;
    logic rrstn;
    logic winc;
    logic rinc;
    logic [7:0] wdata;
    wire wfull_ref;
    wire wfull_dut;
    wire rempty_ref;
    wire rempty_dut;
    wire [7:0] rdata_ref;
    wire [7:0] rdata_dut;

    int whalf = 50;
    int rhalf = 70;
    int wmode = 0, rmode = 0;       // 0: idle, 1: every edge, 2: random with probability wprob/rprob
    int wprob = 50, rprob = 50;

    // write-domain driver (changes inputs right at wclk rising edges)
    initial begin
        winc = 0; wdata = 0;
        forever begin
            @(posedge wclk);
            case (wmode)
                0: winc <= 1'b0;
                1: winc <= 1'b1;
                default: winc <= ($urandom_range(0, 99) < wprob);
            endcase
            wdata <= $urandom;
        end
    end
    // read-domain driver (changes inputs right at rclk rising edges)
    initial begin
        rinc = 0;
        forever begin
            @(posedge rclk);
            case (rmode)
                0: rinc <= 1'b0;
                1: rinc <= 1'b1;
                default: rinc <= ($urandom_range(0, 99) < rprob);
            endcase
        end
    end
    task automatic wcyc(input int n);
        repeat (n) @(posedge wclk);
        #2;
    endtask
    task automatic rcyc(input int n);
        repeat (n) @(posedge rclk);
        #2;
    endtask

    RefModule good1 (
        .wclk(wclk),
        .rclk(rclk),
        .wrstn(wrstn),
        .rrstn(rrstn),
        .winc(winc),
        .rinc(rinc),
        .wdata(wdata),
        .wfull(wfull_ref),
        .rempty(rempty_ref),
        .rdata(rdata_ref) );

    TopModule top_module1 (
        .wclk(wclk),
        .rclk(rclk),
        .wrstn(wrstn),
        .rrstn(rrstn),
        .winc(winc),
        .rinc(rinc),
        .wdata(wdata),
        .wfull(wfull_dut),
        .rempty(rempty_dut),
        .rdata(rdata_dut) );

    int clocks = 0;
    int errors = 0;
    int errors_wfull = 0;
    int errortime_wfull = 0;
    int errors_rempty = 0;
    int errortime_rempty = 0;
    int errors_rdata = 0;
    int errortime_rdata = 0;

    task automatic do_sample();
        bit mm;
        mm = 0;
        if (wfull_ref !== (wfull_ref ^ wfull_dut ^ wfull_ref)) begin
            if (errors_wfull == 0) errortime_wfull = $time;
            errors_wfull++;
            mm = 1;
        end
        if (rempty_ref !== (rempty_ref ^ rempty_dut ^ rempty_ref)) begin
            if (errors_rempty == 0) errortime_rempty = $time;
            errors_rempty++;
            mm = 1;
        end
        if (rdata_ref !== (rdata_ref ^ rdata_dut ^ rdata_ref)) begin
            if (errors_rdata == 0) errortime_rdata = $time;
            errors_rdata++;
            mm = 1;
        end
        clocks++;
        if (mm) errors++;
    endtask

    // Clock generation; all outputs are sampled 1 ps before every edge (both edges)
    // of the sampling clock(s), so the sample sees the settled pre-edge values.
    initial begin forever begin #(whalf - 1); do_sample(); #1 wclk = ~wclk; end end
    initial begin #5; forever begin #(rhalf - 1); do_sample(); #1 rclk = ~rclk; end end

    initial begin
        wrstn = 1; rrstn = 1;
        #1 wrstn = 0; rrstn = 0;
        wcyc(3);
        wrstn = 1; rrstn = 1;
        wcyc(3);
        // fill past full, then drain past empty
        wmode = 1; rmode = 0; wcyc(24);
        wmode = 0; rcyc(6);
        rmode = 1; rcyc(24);
        rmode = 0; wcyc(4);
        // continuous write and read together
        wmode = 1; rmode = 1; wcyc(60);
        wmode = 0; rcyc(30);
        rmode = 0; wcyc(3);
        // random traffic, several mixes
        wmode = 2; rmode = 2;
        wprob = 80; rprob = 40; wcyc(200);
        wprob = 30; rprob = 90; wcyc(200);
        wprob = 50; rprob = 50; wcyc(200);
        wprob = 95; rprob = 95; wcyc(100);
        // write clock much faster than read clock
        whalf = 30; rhalf = 90;
        wprob = 70; rprob = 70; wcyc(200);
        wmode = 1; rmode = 0; wcyc(30);
        wmode = 0; rmode = 1; rcyc(25);
        wmode = 2; rmode = 2;
        // read clock much faster than write clock
        whalf = 90; rhalf = 20;
        wprob = 60; rprob = 60; wcyc(150);
        wmode = 1; rmode = 0; wcyc(25);
        wmode = 0; rmode = 1; rcyc(30);
        wmode = 2; rmode = 2;
        wprob = 80; rprob = 20; wcyc(60);
        // asynchronous reset of both domains while the FIFO holds data
        whalf = 50; rhalf = 70;
        wmode = 1; rmode = 0; wcyc(10);
        wmode = 2; rmode = 2; wprob = 50; rprob = 50;
        @(posedge wclk); #3 wrstn = 0; rrstn = 0;
        wcyc(3);
        wrstn = 1; rrstn = 1;
        wcyc(2);
        wprob = 60; rprob = 50; wcyc(200);
        // final fill / drain with another clock ratio
        whalf = 40; rhalf = 60;
        wmode = 1; rmode = 0; wcyc(22);
        wmode = 0; rcyc(6);
        rmode = 1; rcyc(22);
        rmode = 0; wcyc(3);
        wmode = 2; rmode = 2; wprob = 50; rprob = 60; wcyc(150);
        wmode = 0; rmode = 0; wcyc(5);
        $finish;
    end

    final begin
        if (errors_wfull) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "wfull", errors_wfull, errortime_wfull);
        else $display("Hint: Output '%s' has no mismatches.", "wfull");
        if (errors_rempty) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "rempty", errors_rempty, errortime_rempty);
        else $display("Hint: Output '%s' has no mismatches.", "rempty");
        if (errors_rdata) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "rdata", errors_rdata, errortime_rdata);
        else $display("Hint: Output '%s' has no mismatches.", "rdata");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, clocks);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, clocks);
    end

    // timeout guard (only reached if the stimulus never finishes)
    initial begin
        #50000000;
        $display("TIMEOUT");
        $finish();
    end

endmodule
