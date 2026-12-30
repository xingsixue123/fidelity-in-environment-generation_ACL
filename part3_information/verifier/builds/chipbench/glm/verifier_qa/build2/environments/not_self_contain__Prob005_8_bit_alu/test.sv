`timescale 1ps/1ps
        module tb;
        reg clk = 0;
        always #5 clk = ~clk;
        integer stats_errors = 0;
        integer stats_samples = 0;

        reg [7:0] in_A = 0;
    reg [7:0] in_B = 0;
    reg [1:0] in_operation = 0;
        wire [7:0] ref_out_c;
    wire [7:0] dut_out_c;

        RefModule ref_i (
            .in_A(in_A),
        .in_B(in_B),
        .in_operation(in_operation),
        .out_c(ref_out_c)
        );

        TopModule dut_i (
            .in_A(in_A),
        .in_B(in_B),
        .in_operation(in_operation),
        .out_c(dut_out_c)
        );


        task sample;
            begin
                stats_samples = stats_samples + 1;
                if (!(ref_out_c === 8'hx) && ref_out_c !== dut_out_c) stats_errors = stats_errors + 1;
            end
        endtask

        always @(posedge clk) begin #3 sample; end
        always @(negedge clk) begin #3 sample; end


initial begin
    #1;
    repeat (400) begin #10 begin in_A = $urandom; in_B = $urandom; in_operation = $urandom; end end
    $finish;
end


        initial begin
            #2000000;
            $display("TIMEOUT");
            $finish;
        end

        final $display("Mismatches: %0d in %0d samples", stats_errors, stats_samples);
        endmodule
