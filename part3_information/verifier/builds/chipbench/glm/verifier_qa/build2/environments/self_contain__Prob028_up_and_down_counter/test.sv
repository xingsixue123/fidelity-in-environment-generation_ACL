`timescale 1ps/1ps
        module tb;
        reg clk = 0;
        always #5 clk = ~clk;
        integer stats_errors = 0;
        integer stats_samples = 0;

        reg  rst_n = 0;
    reg  mode = 0;
        wire [3:0] ref_number;
    wire [3:0] dut_number;
    wire  ref_zero;
    wire  dut_zero;

        RefModule ref_i (
            .rst_n(rst_n),
        .mode(mode),
        .number(ref_number),
        .zero(ref_zero)
        );

        TopModule dut_i (
            .rst_n(rst_n),
        .mode(mode),
        .number(dut_number),
        .zero(dut_zero)
        );


        task sample;
            begin
                stats_samples = stats_samples + 1;
                if (!(ref_number === 4'hx) && ref_number !== dut_number) stats_errors = stats_errors + 1;
        if (!(ref_zero === 1'bx) && ref_zero !== dut_zero) stats_errors = stats_errors + 1;
            end
        endtask

        always @(posedge clk) begin #3 sample; end
        always @(negedge clk) begin #3 sample; end


initial begin
    rst_n=0; mode=0;
    repeat (4) @(posedge clk);
    #2 rst_n=1;
    repeat (200) begin #10 mode=$urandom; end
    #2 rst_n=0; #20; #2 rst_n=1;
    repeat (200) begin #10 mode=$urandom; end
    $finish;
end


        initial begin
            #2000000;
            $display("TIMEOUT");
            $finish;
        end

        final $display("Mismatches: %0d in %0d samples", stats_errors, stats_samples);
        endmodule
