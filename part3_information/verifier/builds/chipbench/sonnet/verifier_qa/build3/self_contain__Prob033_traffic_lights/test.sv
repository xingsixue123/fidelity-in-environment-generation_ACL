`timescale 1ns/1ps

// Testbench: rising edges at 5,15,25.. ns; stimulus applied at +1 ns (resets also at other offsets);
// outputs compared at +0.5, +2, +5.5 and +9.5 ns after every rising edge; a reference bit that is X matches anything.
module tb;
    reg clk = 1'b0;
    always #5 clk = ~clk;

    reg        rst_n, pass_request;
    wire [7:0] clock_ref, clock_dut;
    wire       red_ref, red_dut, yellow_ref, yellow_dut, green_ref, green_dut;

    RefModule ref_i (.clk(clk), .rst_n(rst_n), .pass_request(pass_request), .clock(clock_ref),
                     .red(red_ref), .yellow(yellow_ref), .green(green_ref));
    TopModule dut_i (.clk(clk), .rst_n(rst_n), .pass_request(pass_request), .clock(clock_dut),
                     .red(red_dut), .yellow(yellow_dut), .green(green_dut));

    integer errors = 0, samples = 0, err_clock = 0, err_red = 0, err_yellow = 0, err_green = 0;
    integer seed = 32'h7a77c11c;

    function automatic bit bad_bits(input logic [255:0] r, input logic [255:0] d, input int w);
        bad_bits = 1'b0;
        for (int i = 0; i < w; i++)
            if (r[i] !== 1'bx && r[i] !== d[i]) bad_bits = 1'b1;
    endfunction

    task automatic check;
        bit e;
        e = 1'b0;
        if (bad_bits(clock_ref,  clock_dut,  8)) begin e = 1'b1; err_clock++;  end
        if (bad_bits(red_ref,    red_dut,    1)) begin e = 1'b1; err_red++;    end
        if (bad_bits(yellow_ref, yellow_dut, 1)) begin e = 1'b1; err_yellow++; end
        if (bad_bits(green_ref,  green_dut,  1)) begin e = 1'b1; err_green++;  end
        samples++;
        if (e) errors++;
    endtask

    always @(posedge clk) begin
        #0.5 check();
        #1.5 check();
        #3.5 check();
        #4.0 check();
    end

    // before the first rising edge (t = 5 ns): reset was asserted asynchronously at t = 2 ns, so the outputs
    // must already show their reset values
    initial begin
        #3 check();
        #1 check();
    end

    task automatic cyc(input int n);
        repeat (n) begin @(posedge clk); #1; end
    endtask

    // reset assertion between edges (+4 ns), kept for n edges, released between edges or right after an edge
    task automatic reset_pulse(input int n, input int rel_late);
        #3 rst_n = 1'b0;
        if (n > 0) cyc(n); else #2;
        if (rel_late) #3;
        rst_n = 1'b1;
    endtask

    // wait (using the reference's lights/counter as phase markers) for the given phase and counter value, then
    // pulse pass_request for len cycles; the request is sampled at the next edge, where the counter still shows t.
    // phase_sel: 0 green, 1 red, 2 yellow
    task automatic pulse_at(input int t, input int phase_sel, input int len);
        integer guard;
        guard = 0;
        while (!(clock_ref == t && ((phase_sel == 0 && green_ref === 1'b1) || (phase_sel == 1 && red_ref === 1'b1) ||
                                    (phase_sel == 2 && yellow_ref === 1'b1))) && guard < 400) begin
            cyc(1); guard++;
        end
        pass_request = 1'b1; cyc(len); pass_request = 1'b0;
    endtask

    integer i, j, k, r, m;
    initial begin
        pass_request = 1'b0;
        rst_n = 1'b1;
        #2 rst_n = 1'b0;                 // asynchronous assertion before the first edge
        cyc(3);
        rst_n = 1'b1;
        // ---- 1: two full periods without any request (edge numbers counted from the release: red on at edge 3)
        cyc(160);
        // ---- 2: a one-cycle request sampled at every phase of a 75-cycle period, once per period
        for (k = 1; k <= 75; k++) begin
            for (m = 1; m <= 75; m++) begin
                pass_request = (m == k);
                cyc(1);
            end
        end
        pass_request = 1'b0;
        // ---- 2b: one request at every counter value of the green phase (the period shortens after each request)
        for (k = 60; k >= 1; k--) begin pulse_at(k, 0, 1 + (k % 3)); cyc(1); end
        for (k = 1; k <= 60; k++)  begin pulse_at(k, 0, 1);          cyc(k % 4); end
        // requests at every counter value of the red and yellow phases (must be ignored)
        for (k = 1; k <= 10; k++) begin pulse_at(k, 1, 1 + (k % 2)); cyc(1); end
        for (k = 1; k <= 5; k++)  begin pulse_at(k, 2, 1 + (k % 2)); cyc(1); end
        for (k = 10; k >= 1; k--) begin pulse_at(k, 1, 1); cyc(k % 3); end
        // ---- 3: request held high for whole periods and for partial periods
        pass_request = 1'b1; cyc(160); pass_request = 1'b0; cyc(10);
        for (k = 0; k < 8; k++) begin
            for (m = 1; m <= 75; m++) begin
                pass_request = (m >= 5 + k * 9) && (m < 20 + k * 9);
                cyc(1);
            end
        end
        pass_request = 1'b0;
        // ---- 4: two-cycle and three-cycle requests around the 10/11/12 boundary of the green countdown
        for (k = 0; k < 30; k++) begin
            for (m = 1; m <= 75; m++) begin
                pass_request = (m >= 20 + k) && (m < 22 + k + (k % 2));
                cyc(1);
            end
        end
        pass_request = 1'b0;
        // 4b: requests of 1..4 cycles around the 10/11/12 boundary
        for (k = 8; k <= 16; k++) begin
            for (m = 1; m <= 4; m++) begin pulse_at(k, 0, m); cyc(2 * m); end
        end
        // ---- 5: random requests with various densities
        for (j = 0; j < 4; j++) begin
            for (i = 0; i < 1000; i++) begin
                r = $random(seed);
                pass_request = (j == 0) ? (r[7:0] < 8'd3) : (j == 1) ? (r[7:0] < 8'd12) : (j == 2) ? (r[7:0] < 8'd40) : r[0];
                cyc(1);
            end
        end
        pass_request = 1'b0;
        // ---- 6: resets at every phase (between edges); request random during/after
        for (k = 0; k < 90; k++) begin
            r = $random(seed);
            reset_pulse(r[1:0] % 3, r[2]);                    // 0: pulse between two edges, 1/2 edges long
            pass_request = r[3];
            cyc(k % 85);
            pass_request = 1'b0;
            if (k % 7 == 0) begin pass_request = 1'b1; cyc(3); pass_request = 1'b0; end
        end
        // reset released right at the start, reset in startup states (after 0,1,2,3 edges), request high from the release
        for (k = 0; k < 6; k++) begin
            reset_pulse(1, 0);
            pass_request = 1'b1;
            cyc(k);
            pass_request = 1'b0;
            #3 rst_n = 1'b0;
            #2 rst_n = 1'b1;
            cyc(2 * k);
        end
        // ---- 7: request held high through reset release and then for a while
        #3 rst_n = 1'b0; pass_request = 1'b1; cyc(2);
        rst_n = 1'b1;
        cyc(100);
        pass_request = 1'b0;
        cyc(200);
        // ---- 8: random with random resets
        for (i = 0; i < 4000; i++) begin
            r = $random(seed);
            pass_request = (r[7:0] < 8'd20);
            if (r[23:12] == 12'd0) begin
                reset_pulse(r[9:8] % 3, r[10]);
                pass_request = r[11];
            end
            cyc(1);
        end
        cyc(5);
        $finish;
    end

    final begin
        if (err_clock)  $display("Hint: Output 'clock' has %0d mismatching samples.", err_clock);
        else            $display("Hint: Output 'clock' has no mismatches.");
        if (err_red)    $display("Hint: Output 'red' has %0d mismatching samples.", err_red);
        else            $display("Hint: Output 'red' has no mismatches.");
        if (err_yellow) $display("Hint: Output 'yellow' has %0d mismatching samples.", err_yellow);
        else            $display("Hint: Output 'yellow' has no mismatches.");
        if (err_green)  $display("Hint: Output 'green' has %0d mismatching samples.", err_green);
        else            $display("Hint: Output 'green' has no mismatches.");
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #20000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
