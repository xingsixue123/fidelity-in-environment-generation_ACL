`timescale 1ps/1ps
        module tb;
        reg clk = 0;
        always #5 clk = ~clk;
        integer stats_errors = 0;
        integer stats_samples = 0;

        reg  rst_n = 0;
        wire  ref_data;
    wire  dut_data;

        RefModule ref_i (
            .rst_n(rst_n),
        .data(ref_data)
        );

        TopModule dut_i (
            .rst_n(rst_n),
        .data(dut_data)
        );


        task sample;
            begin
                stats_samples = stats_samples + 1;
                if (!(ref_data === 1'bx) && ref_data !== dut_data) stats_errors = stats_errors + 1;
            end
        endtask

        always @(posedge clk) begin #3 sample; end
        always @(negedge clk) begin #3 sample; end


initial begin
    rst_n=0;
    repeat (4) @(posedge clk);
    #2 rst_n=1;
    repeat (100) @(posedge clk);
    #2 rst_n=0; #20; #2 rst_n=1;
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
