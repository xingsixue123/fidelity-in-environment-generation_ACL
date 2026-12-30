`timescale 1ps/1ps
        module tb;
        reg clk = 0;
        always #5 clk = ~clk;
        integer stats_errors = 0;
        integer stats_samples = 0;

        reg  rst_n = 0;
    reg  data = 0;
        wire  ref_match;
    wire  dut_match;
    wire  ref_not_match;
    wire  dut_not_match;

        RefModule ref_i (
            .rst_n(rst_n),
        .data(data),
        .match(ref_match),
        .not_match(ref_not_match)
        );

        TopModule dut_i (
            .rst_n(rst_n),
        .data(data),
        .match(dut_match),
        .not_match(dut_not_match)
        );


        task sample;
            begin
                stats_samples = stats_samples + 1;
                if (!(ref_match === 1'bx) && ref_match !== dut_match) stats_errors = stats_errors + 1;
        if (!(ref_not_match === 1'bx) && ref_not_match !== dut_not_match) stats_errors = stats_errors + 1;
            end
        endtask

        always @(posedge clk) begin #3 sample; end
        always @(negedge clk) begin #3 sample; end


initial begin
    rst_n = 0; data = 0;
    repeat (4) @(posedge clk);
    #2 rst_n = 1;
    #10 data=0; #10 data=1; #10 data=1; #10 data=1; #10 data=0; #10 data=0;
    #10 data=1; #10 data=0; #10 data=0; #10 data=1; #10 data=0; #10 data=1;
    repeat (120) begin #10 data = $urandom; end
    #2 rst_n = 0; #20; #2 rst_n = 1;
    repeat (120) begin #10 data = $urandom; end
    $finish;
end


        initial begin
            #2000000;
            $display("TIMEOUT");
            $finish;
        end

        final $display("Mismatches: %0d in %0d samples", stats_errors, stats_samples);
        endmodule
