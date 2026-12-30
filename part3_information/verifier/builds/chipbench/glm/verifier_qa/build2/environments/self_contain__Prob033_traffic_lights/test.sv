`timescale 1ps/1ps
        module tb;
        reg clk = 0;
        always #5 clk = ~clk;
        integer stats_errors = 0;
        integer stats_samples = 0;

        reg  rst_n = 0;
    reg  pass_request = 0;
        wire [7:0] ref_clock;
    wire [7:0] dut_clock;
    wire  ref_red;
    wire  dut_red;
    wire  ref_yellow;
    wire  dut_yellow;
    wire  ref_green;
    wire  dut_green;

        RefModule ref_i (
            .rst_n(rst_n),
        .pass_request(pass_request),
        .clock(ref_clock),
        .red(ref_red),
        .yellow(ref_yellow),
        .green(ref_green)
        );

        TopModule dut_i (
            .rst_n(rst_n),
        .pass_request(pass_request),
        .clock(dut_clock),
        .red(dut_red),
        .yellow(dut_yellow),
        .green(dut_green)
        );


        task sample;
            begin
                stats_samples = stats_samples + 1;
                if (!(ref_clock === 8'hx) && ref_clock !== dut_clock) stats_errors = stats_errors + 1;
        if (!(ref_red === 1'bx) && ref_red !== dut_red) stats_errors = stats_errors + 1;
        if (!(ref_yellow === 1'bx) && ref_yellow !== dut_yellow) stats_errors = stats_errors + 1;
        if (!(ref_green === 1'bx) && ref_green !== dut_green) stats_errors = stats_errors + 1;
            end
        endtask

        always @(posedge clk) begin #3 sample; end
        always @(negedge clk) begin #3 sample; end


initial begin
    rst_n=0; pass_request=0;
    repeat (4) @(posedge clk);
    #2 rst_n=1;
    repeat (100) @(posedge clk);
    #2 pass_request=1;
    repeat (20) @(posedge clk);
    #2 pass_request=0;
    repeat (100) @(posedge clk);
    #2 pass_request=1;
    repeat (20) @(posedge clk);
    #2 pass_request=0;
    repeat (100) @(posedge clk);
    #2 rst_n=0;
    repeat (5) @(posedge clk);
    #2 rst_n=1;
    repeat (100) @(posedge clk);
    $finish;
end


        initial begin
            #2000000;
            $display("TIMEOUT");
            $finish;
        end

        final $display("Mismatches: %0d in %0d samples", stats_errors, stats_samples);
        endmodule
