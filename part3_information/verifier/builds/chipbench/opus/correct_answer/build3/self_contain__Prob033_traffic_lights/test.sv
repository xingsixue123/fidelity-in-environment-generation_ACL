`timescale 1 ps/1 ps

// Traffic lights: several undisturbed red/green/yellow cycles, pedestrian requests at random moments
// (single-cycle and long; at clock > 10, = 10, < 10 in green, and outside green), asynchronous resets in every phase
// (checked immediately).
module tb();
    logic rst_n;
    logic pass_request;
    wire [7:0] clock_ref, clock_dut;
    wire red_ref, red_dut;
    wire yellow_ref, yellow_dut;
    wire green_ref, green_dut;

    reg clk = 0;
    initial forever #5 clk = ~clk;

    RefModule good1 (.clk(clk), .rst_n(rst_n), .pass_request(pass_request), .clock(clock_ref), .red(red_ref), .yellow(yellow_ref), .green(green_ref));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .pass_request(pass_request), .clock(clock_dut), .red(red_dut), .yellow(yellow_dut), .green(green_dut));

    int errors = 0, samples = 0;
    int errc[4]; int errt[4];
    bit chk_en = 0;
    bit en_clock = 1;
    bit en_red = 1;
    bit en_yellow = 1;
    bit en_green = 1;

    task automatic note(input int i, inout bit bad);
        if (errc[i] == 0) errt[i] = $time;
        errc[i]++; bad = 1;
    endtask

    task automatic check();
        bit bad;
        bad = 0;
        if (chk_en) begin
            samples++;
            if (en_clock && clock_ref !== 'x && clock_ref !== clock_dut) note(0, bad);
            if (en_red && red_ref !== 'x && red_ref !== red_dut) note(1, bad);
            if (en_yellow && yellow_ref !== 'x && yellow_ref !== yellow_dut) note(2, bad);
            if (en_green && green_ref !== 'x && green_ref !== green_dut) note(3, bad);
            if (bad) errors++;
        end
    endtask

    // sample 1 ps before every clock edge
    initial begin #4; forever begin check(); #5; end end

    // assert rst_n 2 ps after a falling edge, release it 1..3 or 6..8 ps after a later falling edge
    task automatic async_reset(input int cycles);
        #2 rst_n = 0;
        repeat (cycles) @(negedge clk);
        #($urandom_range(0, 1) ? $urandom_range(1, 3) : $urandom_range(6, 8)) rst_n = 1;
    endtask

    initial begin : stimulus
        rst_n = 0; pass_request = 0;
        @(negedge clk); chk_en = 1;
        @(negedge clk); #3 rst_n = 1;
        repeat (250) @(negedge clk);
        repeat (120) begin
            case ($urandom_range(0, 5))
                0: begin pass_request = 1; @(negedge clk); pass_request = 0; end
                1: begin pass_request = 1; repeat ($urandom_range(2, 30)) @(negedge clk); pass_request = 0; end
                2: if ($urandom_range(0, 4) == 0) async_reset($urandom_range(0, 2));
                default: ;
            endcase
            repeat ($urandom_range(1, 60)) @(negedge clk);
        end
        report();
        $finish;
    end

    task automatic report();
        if (errc[0]) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "clock", errc[0], errt[0]);
        else $display("Hint: Output '%s' has no mismatches.", "clock");
        if (errc[1]) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "red", errc[1], errt[1]);
        else $display("Hint: Output '%s' has no mismatches.", "red");
        if (errc[2]) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "yellow", errc[2], errt[2]);
        else $display("Hint: Output '%s' has no mismatches.", "yellow");
        if (errc[3]) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "green", errc[3], errt[3]);
        else $display("Hint: Output '%s' has no mismatches.", "green");
        $display("Hint: Total mismatched samples is %0d out of %0d samples", errors, samples);
    endtask

    final begin
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end

    initial begin
        #10000000;
        $display("TIMEOUT");
        $finish();
    end
endmodule
