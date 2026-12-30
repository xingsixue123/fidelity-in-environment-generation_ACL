`timescale 1ns/1ps
// Testbench for the signal generator. Inputs change after a clock edge (or between edges), outputs of RefModule and
// TopModule are compared (with !==) 4ns and 9ns after every posedge plus extra points around async reset events.
// wave_choice is only ever 0/1/2. A switch to the square wave while wave==20 is never stimulated (the prompt does not
// say whether the 20 held at selection counts as the "20 for 10 clocks" phase).
module tb;
    reg clk = 0;
    always #5 clk = ~clk;          // posedges at 5,15,25,...

    reg        rst_n;
    reg  [1:0] wave_choice;
    wire [4:0] wave_ref, wave_dut;

    RefModule ref_i (.clk(clk), .rst_n(rst_n), .wave_choice(wave_choice), .wave(wave_ref));
    TopModule dut_i (.clk(clk), .rst_n(rst_n), .wave_choice(wave_choice), .wave(wave_dut));

    integer errors = 0, samples = 0;
    task automatic check(input integer tag);
        begin
            samples = samples + 1;
            if (wave_ref !== wave_dut) begin
                errors = errors + 1;
                if (errors <= 5) $display("MISMATCH t=%0t tag=%0d choice=%0d wave ref=%0d dut=%0d", $time, tag, wave_choice, wave_ref, wave_dut);
            end
        end
    endtask

    always @(posedge clk) begin
        #4 check(1);
        #5 check(2);
    end

    task automatic cyc(input integer n); repeat (n) @(posedge clk); endtask

    reg [1:0] cur;                         // selection currently driven

    function automatic ok_sel(input [1:0] s);   // selection allowed now?
        ok_sel = !(s == 2'd0 && cur != 2'd0 && wave_ref == 5'd20);
    endfunction

    // change selection (call anywhere between edges); returns without change if not allowed
    task automatic try_sel(input [1:0] s);
        begin
            if (ok_sel(s)) begin wave_choice = s; cur = s; end
        end
    endtask

    // change selection at +1 after an edge, waiting cycles until allowed
    task automatic set_sel(input [1:0] s);
        begin
            while (!ok_sel(s)) begin @(posedge clk); #1; end
            wave_choice = s; cur = s;
        end
    endtask

    // synchronous-looking reset: assert at +1 for n clocks, release at +1 after an edge
    task automatic do_reset(input integer n);
        begin
            rst_n = 0; #1 check(3);
            cyc(n); #1 rst_n = 1; #1 check(4);
        end
    endtask

    // async reset asserted at absolute offset o1 (ns after the last posedge, 1..6; immediately if already later),
    // pulse of 1ns if nedges==0 (touches no clock edge), otherwise held across 'nedges' edges and released at +o2 (1..7)
    task automatic async_reset(input integer o1, input integer nedges, input integer o2);
        real off, d;
        begin
            off = ($realtime - 5.0) - 10.0 * $floor(($realtime - 5.0) / 10.0);
            d = o1 - off;
            if (d > 0) #(d);
            rst_n = 0; #0.5 check(5); #0.5 check(6);
            if (nedges == 0) begin
                rst_n = 1; #0.5 check(7);
            end else begin
                cyc(nedges); #(o2); rst_n = 1; #0.5 check(7);
            end
        end
    endtask

    // random run: n cycles. pchg = 1/pchg chance of a selection change each cycle, prst = 1/prst chance of an async reset
    task automatic rand_run(input integer n, input integer pchg, input integer prst);
        integer i, k, nh;
        begin
            for (i = 0; i < n; i = i + 1) begin
                @(posedge clk); #1;
                if (pchg > 0 && ($urandom % pchg) == 0) begin
                    k = $urandom % 3;
                    #($urandom % 6);
                    try_sel(k);
                end
                if (prst > 0 && ($urandom % prst) == 0) begin
                    nh = $urandom % 4;
                    if (nh == 0) async_reset(1 + ($urandom % 6), 0, 1);
                    else         async_reset(1 + ($urandom % 6), nh, 1 + ($urandom % 7));
                    if (($urandom % 2) == 0) begin   // maybe change selection right after release
                        k = $urandom % 3; try_sel(k);
                    end
                end
            end
        end
    endtask

    integer a, b, n, c, i;
    initial begin
        rst_n = 0; wave_choice = 0; cur = 0;
        cyc(3); #1 rst_n = 1;                    // release shortly after a posedge, square selected
        cyc(110);                                // several square periods
        // each waveform alone from reset release, many periods
        for (c = 0; c < 3; c = c + 1) begin
            @(posedge clk); #1 rst_n = 0; wave_choice = c; cur = c; #1 check(8);
            cyc(2); #1 rst_n = 1;
            cyc(130);
        end
        // reset released between clock edges with each selection
        for (c = 0; c < 3; c = c + 1) begin
            @(posedge clk); #1 rst_n = 0; wave_choice = c; cur = c;
            cyc(2); #5 rst_n = 1;
            cyc(90);
        end
        // switching matrix: run A from reset for n clocks, switch to B (continues from current value), run B
        for (a = 0; a < 3; a = a + 1)
            for (b = 0; b < 3; b = b + 1)
                if (a != b)
                    for (n = 0; n <= 46; n = n + 1) begin
                        @(posedge clk); #1 rst_n = 0; wave_choice = a; cur = a; #1 check(9);
                        cyc(2); #1 rst_n = 1;
                        cyc(n);
                        #1 set_sel(b);
                        cyc(52);
                    end
        // chained switches: A, B, A again (re-selection restarts square hold / triangle direction)
        for (a = 0; a < 3; a = a + 1)
            for (b = 0; b < 3; b = b + 1)
                if (a != b)
                    for (n = 0; n <= 25; n = n + 1) begin
                        @(posedge clk); #1 rst_n = 0; wave_choice = a; cur = a; #1 check(9);
                        cyc(2); #1 rst_n = 1;
                        cyc(7 + n);
                        #1 set_sel(b);
                        cyc(n % 13);
                        #1 set_sel(a);
                        cyc(45);
                    end
        // async reset at every phase of each waveform
        for (c = 0; c < 3; c = c + 1)
            for (n = 0; n <= 62; n = n + 1) begin
                @(posedge clk); #1 rst_n = 0; wave_choice = c; cur = c; #1 check(9);
                cyc(2); #1 rst_n = 1;
                cyc(n);
                async_reset(1 + (n % 6), (n % 3 == 0) ? 0 : 1 + (n % 2), 1 + (n % 5));
                cyc(25);
            end
        // switch every cycle / every few cycles
        for (i = 0; i < 6; i = i + 1) begin
            rand_run(1500, 1 + i, 0);
        end
        // long random runs: slow switching (many full periods), fast switching, with and without resets
        rand_run(6000, 90, 0);
        rand_run(6000, 40, 0);
        rand_run(6000, 15, 0);
        rand_run(4000, 4, 0);
        rand_run(4000, 2, 0);
        rand_run(6000, 60, 150);
        rand_run(6000, 12, 60);
        rand_run(4000, 3, 25);
        rand_run(3000, 0, 40);
        rand_run(3000, 30, 8);
        // finish with a clean steady run of each waveform
        @(posedge clk); #1 try_sel(1); cyc(60); #1 try_sel(2); cyc(100); #1 set_sel(0); cyc(80);
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);
    initial begin #50000000; $display("TIMEOUT"); $finish; end
endmodule
