`timescale 1ps/1ps
        module tb;
        reg clk = 0;
        always #5 clk = ~clk;
        integer stats_errors = 0;
        integer stats_samples = 0;

        reg  A = 0;
    reg  B = 0;
    reg  Ci = 0;
        wire  ref_D;
    wire  dut_D;
    wire  ref_Co;
    wire  dut_Co;

        RefModule ref_i (
            .A(A),
        .B(B),
        .Ci(Ci),
        .D(ref_D),
        .Co(ref_Co)
        );

        TopModule dut_i (
            .A(A),
        .B(B),
        .Ci(Ci),
        .D(dut_D),
        .Co(dut_Co)
        );


        task sample;
            begin
                stats_samples = stats_samples + 1;
                if (!(ref_D === 1'bx) && ref_D !== dut_D) stats_errors = stats_errors + 1;
        if (!(ref_Co === 1'bx) && ref_Co !== dut_Co) stats_errors = stats_errors + 1;
            end
        endtask

        always @(posedge clk) begin #3 sample; end
        always @(negedge clk) begin #3 sample; end


initial begin
    #1;
    repeat (300) begin #10 {A,B,Ci} = $urandom; end
    $finish;
end


        initial begin
            #2000000;
            $display("TIMEOUT");
            $finish;
        end

        final $display("Mismatches: %0d in %0d samples", stats_errors, stats_samples);
        endmodule
