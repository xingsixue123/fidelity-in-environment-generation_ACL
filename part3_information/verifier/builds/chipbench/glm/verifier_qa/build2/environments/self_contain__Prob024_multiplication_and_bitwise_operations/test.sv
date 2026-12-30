`timescale 1ps/1ps
        module tb;
        reg clk = 0;
        always #5 clk = ~clk;
        integer stats_errors = 0;
        integer stats_samples = 0;

        reg [7:0] A = 0;
        wire [15:0] ref_B;
    wire [15:0] dut_B;

        RefModule ref_i (
            .A(A),
        .B(ref_B)
        );

        TopModule dut_i (
            .A(A),
        .B(dut_B)
        );


        task sample;
            begin
                stats_samples = stats_samples + 1;
                if (!(ref_B === 16'hx) && ref_B !== dut_B) stats_errors = stats_errors + 1;
            end
        endtask

        always @(posedge clk) begin #3 sample; end
        always @(negedge clk) begin #3 sample; end


initial begin
    #1;
    repeat (300) begin #10 A=$urandom; end
    $finish;
end


        initial begin
            #2000000;
            $display("TIMEOUT");
            $finish;
        end

        final $display("Mismatches: %0d in %0d samples", stats_errors, stats_samples);
        endmodule
