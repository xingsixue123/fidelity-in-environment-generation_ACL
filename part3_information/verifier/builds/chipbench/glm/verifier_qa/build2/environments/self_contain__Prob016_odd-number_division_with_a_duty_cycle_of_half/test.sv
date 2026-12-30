`timescale 1ps/1ps
        module tb;
        reg clk = 0;
        always #5 clk = ~clk;
        integer stats_errors = 0;
        integer stats_samples = 0;

        reg  clk_in = 0;
    reg  rst = 0;
        wire  ref_clk_out7;
    wire  dut_clk_out7;

        RefModule ref_i (
            .clk_in(clk_in),
        .rst(rst),
        .clk_out7(ref_clk_out7)
        );

        TopModule dut_i (
            .clk_in(clk_in),
        .rst(rst),
        .clk_out7(dut_clk_out7)
        );


        task sample;
            begin
                stats_samples = stats_samples + 1;
                if (!(ref_clk_out7 === 1'bx) && ref_clk_out7 !== dut_clk_out7) stats_errors = stats_errors + 1;
            end
        endtask

        always @(posedge clk) begin #3 sample; end
        always @(negedge clk) begin #3 sample; end


initial begin
    rst=0;
    repeat (5) @(posedge clk_in);
    #2 rst=1;
    repeat (100) @(posedge clk_in);
    #2 rst=0;
    repeat (5) @(posedge clk_in);
    #2 rst=1;
    repeat (100) @(posedge clk_in);
    $finish;
end


        initial begin
            #2000000;
            $display("TIMEOUT");
            $finish;
        end

        final $display("Mismatches: %0d in %0d samples", stats_errors, stats_samples);
        endmodule
