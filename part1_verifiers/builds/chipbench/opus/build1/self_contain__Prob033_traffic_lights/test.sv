`timescale 1 ps/1 ps

module tb();
    reg clk = 1'b0;
    initial forever #5 clk = ~clk;

    logic rst_n;
    logic pass_request;
    wire  [7:0] clock_ref;
    wire  [7:0] clock_dut;
    wire  red_ref;
    wire  red_dut;
    wire  yellow_ref;
    wire  yellow_dut;
    wire  green_ref;
    wire  green_dut;

    reg chk_en = 1'b1;   // sampling enable (stimulus may clear it, e.g. while an unspecified-type reset is active)
    integer errors = 0, samples = 0;
    integer err_clock = 0, errt_clock = 0;
    integer err_red = 0, errt_red = 0;
    integer err_yellow = 0, errt_yellow = 0;
    integer err_green = 0, errt_green = 0;

    RefModule  good1 (
        .clk(clk),
        .rst_n(rst_n),
        .pass_request(pass_request),
        .clock(clock_ref),
        .red(red_ref),
        .yellow(yellow_ref),
        .green(green_ref) );

    TopModule  top_module1 (
        .clk(clk),
        .rst_n(rst_n),
        .pass_request(pass_request),
        .clock(clock_dut),
        .red(red_dut),
        .yellow(yellow_dut),
        .green(green_dut) );

    task automatic tb_sample;
        bit bad;
        bad = 1'b0;
        if (chk_en) begin
            samples = samples + 1;
            if (clock_ref !== (clock_ref ^ clock_dut ^ clock_ref)) begin   // reference X bits = don't care
                if (err_clock == 0) errt_clock = $time;
                err_clock = err_clock + 1;
                bad = 1'b1;
            end
            if (red_ref !== (red_ref ^ red_dut ^ red_ref)) begin   // reference X bits = don't care
                if (err_red == 0) errt_red = $time;
                err_red = err_red + 1;
                bad = 1'b1;
            end
            if (yellow_ref !== (yellow_ref ^ yellow_dut ^ yellow_ref)) begin   // reference X bits = don't care
                if (err_yellow == 0) errt_yellow = $time;
                err_yellow = err_yellow + 1;
                bad = 1'b1;
            end
            if (green_ref !== (green_ref ^ green_dut ^ green_ref)) begin   // reference X bits = don't care
                if (err_green == 0) errt_green = $time;
                err_green = err_green + 1;
                bad = 1'b1;
            end
            if (bad) errors = errors + 1;
        end
    endtask

    always @(posedge clk) begin #2 tb_sample; end
    always @(negedge clk) begin #2 tb_sample; end

    task automatic tb_reset_pulse(input integer ncyc);
        @(posedge clk); #3 rst_n = 1'b0;
        repeat (ncyc) @(negedge clk);
        rst_n = 1'b1;
    endtask

    initial begin : stimulus

        integer k, c;
        rst_n = 1'b0; pass_request = 1'b0;
        repeat (3) @(negedge clk);
        rst_n = 1'b1;
        repeat (170) @(negedge clk);                       // two full undisturbed cycles (75 each)
        // pedestrian request at many points of the green phase (remaining time > 10, = 11, = 10, < 10)
        for (c = 0; c < 8; c = c + 1) begin
            while (!(green_ref === 1'b1)) @(negedge clk);
            case (c)
                0: ;                                         // right at the start of green
                1: repeat (20) @(negedge clk);
                2: while (clock_ref !== 8'd12) @(negedge clk);
                3: while (clock_ref !== 8'd11) @(negedge clk);
                4: while (clock_ref !== 8'd10) @(negedge clk);
                5: while (clock_ref !== 8'd4) @(negedge clk);
                6: while (clock_ref !== 8'd1) @(negedge clk);
                default: repeat (45) @(negedge clk);
            endcase
            pass_request = 1'b1; @(negedge clk); pass_request = 1'b0;
            while (green_ref === 1'b1) @(negedge clk);
        end
        // request held high for a long time (all phases)
        pass_request = 1'b1; repeat (200) @(negedge clk); pass_request = 1'b0;
        // random requests and resets (also during the start-up sequence)
        for (k = 0; k < 3000; k = k + 1) begin
            @(negedge clk);
            pass_request = ($urandom % 25 == 0);
            if (k % 700 == 650) tb_reset_pulse(1 + $urandom % 2);
            if (k == 1801) begin tb_reset_pulse(1); @(negedge clk); tb_reset_pulse(2); end
        end
        pass_request = 0; repeat (10) @(negedge clk);
        #1 $finish;
    end

    final begin
        if (err_clock) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "clock", err_clock, errt_clock);
        else $display("Hint: Output '%s' has no mismatches.", "clock");
        if (err_red) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "red", err_red, errt_red);
        else $display("Hint: Output '%s' has no mismatches.", "red");
        if (err_yellow) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "yellow", err_yellow, errt_yellow);
        else $display("Hint: Output '%s' has no mismatches.", "yellow");
        if (err_green) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "green", err_green, errt_green);
        else $display("Hint: Output '%s' has no mismatches.", "green");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #2000000
        $display("TIMEOUT");
        $finish();
    end

endmodule
