`timescale 1 ps/1 ps

module tb();
    reg clk = 1'b0;
    initial forever #5 clk = ~clk;

    logic rst_n;
    wire  [5:0] second_ref;
    wire  [5:0] second_dut;
    wire  [5:0] minute_ref;
    wire  [5:0] minute_dut;

    reg chk_en = 1'b1;   // sampling enable (stimulus may clear it, e.g. while an unspecified-type reset is active)
    integer errors = 0, samples = 0;
    integer err_second = 0, errt_second = 0;
    integer err_minute = 0, errt_minute = 0;

    RefModule  good1 (
        .clk(clk),
        .rst_n(rst_n),
        .second(second_ref),
        .minute(minute_ref) );

    TopModule  top_module1 (
        .clk(clk),
        .rst_n(rst_n),
        .second(second_dut),
        .minute(minute_dut) );

    task automatic tb_sample;
        bit bad;
        bad = 1'b0;
        if (chk_en) begin
            samples = samples + 1;
            if (second_ref !== (second_ref ^ second_dut ^ second_ref)) begin   // reference X bits = don't care
                if (err_second == 0) errt_second = $time;
                err_second = err_second + 1;
                bad = 1'b1;
            end
            if (minute_ref !== (minute_ref ^ minute_dut ^ minute_ref)) begin   // reference X bits = don't care
                if (err_minute == 0) errt_minute = $time;
                err_minute = err_minute + 1;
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

        rst_n = 1'b0;
        repeat (3) @(negedge clk);
        rst_n = 1'b1;
        repeat (200) @(negedge clk);
        tb_reset_pulse(2);
        repeat (3700) @(negedge clk);        // reaches minute == 60 and pauses
        repeat (100) @(negedge clk);
        tb_reset_pulse(1);
        repeat (130) @(negedge clk);
        #1 $finish;
    end

    final begin
        if (err_second) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "second", err_second, errt_second);
        else $display("Hint: Output '%s' has no mismatches.", "second");
        if (err_minute) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "minute", err_minute, errt_minute);
        else $display("Hint: Output '%s' has no mismatches.", "minute");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #5000000
        $display("TIMEOUT");
        $finish();
    end

endmodule
