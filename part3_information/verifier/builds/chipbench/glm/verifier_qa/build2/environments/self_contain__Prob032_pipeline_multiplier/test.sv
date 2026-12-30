`timescale 1ps/1ps
        module tb;
        reg clk = 0;
        always #5 clk = ~clk;
        integer stats_errors = 0;
        integer stats_samples = 0;

        reg  rst_n = 0;
    reg [3:0] mul_a = 0;
    reg [3:0] mul_b = 0;
        wire [7:0] ref_mul_out;
    wire [7:0] dut_mul_out;

        RefModule ref_i (
            .rst_n(rst_n),
        .mul_a(mul_a),
        .mul_b(mul_b),
        .mul_out(ref_mul_out)
        );

        TopModule dut_i (
            .rst_n(rst_n),
        .mul_a(mul_a),
        .mul_b(mul_b),
        .mul_out(dut_mul_out)
        );


        task sample;
            begin
                stats_samples = stats_samples + 1;
                if (!(ref_mul_out === 8'hx) && ref_mul_out !== dut_mul_out) stats_errors = stats_errors + 1;
            end
        endtask

        always @(posedge clk) begin #3 sample; end
        always @(negedge clk) begin #3 sample; end


initial begin
    rst_n=0; mul_a=0; mul_b=0;
    repeat (4) @(posedge clk);
    #2 rst_n=1;
    repeat (300) begin #10 begin mul_a=$urandom; mul_b=$urandom; end end
    #2 rst_n=0;
    repeat (5) @(posedge clk);
    #2 rst_n=1;
    repeat (300) begin #10 begin mul_a=$urandom; mul_b=$urandom; end end
    $finish;
end


        initial begin
            #2000000;
            $display("TIMEOUT");
            $finish;
        end

        final $display("Mismatches: %0d in %0d samples", stats_errors, stats_samples);
        endmodule
