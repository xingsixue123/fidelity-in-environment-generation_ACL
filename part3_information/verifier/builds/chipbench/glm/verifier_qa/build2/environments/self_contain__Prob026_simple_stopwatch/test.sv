`timescale 1ps/1ps
        module tb;
        reg clk = 0;
        always #5 clk = ~clk;
        integer stats_errors = 0;
        integer stats_samples = 0;

        reg  rst_n = 0;
        wire [5:0] ref_second;
    wire [5:0] dut_second;
    wire [5:0] ref_minute;
    wire [5:0] dut_minute;

        RefModule ref_i (
            .rst_n(rst_n),
        .second(ref_second),
        .minute(ref_minute)
        );

        TopModule dut_i (
            .rst_n(rst_n),
        .second(dut_second),
        .minute(dut_minute)
        );


        task sample;
            begin
                stats_samples = stats_samples + 1;
                if (!(ref_second === 6'hx) && ref_second !== dut_second) stats_errors = stats_errors + 1;
        if (!(ref_minute === 6'hx) && ref_minute !== dut_minute) stats_errors = stats_errors + 1;
            end
        endtask

        always @(posedge clk) begin #3 sample; end
        always @(negedge clk) begin #3 sample; end


initial begin
    rst_n=0;
    repeat (4) @(posedge clk);
    #2 rst_n=1;
    repeat (3700) @(posedge clk);
    #2 rst_n=0;
    repeat (5) @(posedge clk);
    #2 rst_n=1;
    repeat (3700) @(posedge clk);
    $finish;
end


        initial begin
            #2000000;
            $display("TIMEOUT");
            $finish;
        end

        final $display("Mismatches: %0d in %0d samples", stats_errors, stats_samples);
        endmodule
