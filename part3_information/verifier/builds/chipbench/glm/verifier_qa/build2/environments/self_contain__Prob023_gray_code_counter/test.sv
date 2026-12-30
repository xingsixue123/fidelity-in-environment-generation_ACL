`timescale 1ps/1ps
        module tb;
        reg clk = 0;
        always #5 clk = ~clk;
        integer stats_errors = 0;
        integer stats_samples = 0;

        reg  rst_n = 0;
        wire [3:0] ref_gray_out;
    wire [3:0] dut_gray_out;

        RefModule ref_i (
            .rst_n(rst_n),
        .gray_out(ref_gray_out)
        );

        TopModule dut_i (
            .rst_n(rst_n),
        .gray_out(dut_gray_out)
        );


        task sample;
            begin
                stats_samples = stats_samples + 1;
                if (!(ref_gray_out === 4'hx) && ref_gray_out !== dut_gray_out) stats_errors = stats_errors + 1;
            end
        endtask

        always @(posedge clk) begin #3 sample; end
        always @(negedge clk) begin #3 sample; end


initial begin
    rst_n=0;
    repeat (4) @(posedge clk);
    #2 rst_n=1;
    repeat (80) @(posedge clk);
    #2 rst_n=0; #20; #2 rst_n=1;
    repeat (80) @(posedge clk);
    $finish;
end


        initial begin
            #2000000;
            $display("TIMEOUT");
            $finish;
        end

        final $display("Mismatches: %0d in %0d samples", stats_errors, stats_samples);
        endmodule
