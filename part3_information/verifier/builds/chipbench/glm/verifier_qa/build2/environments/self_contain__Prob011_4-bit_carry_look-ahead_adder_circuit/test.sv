`timescale 1ps/1ps
        module tb;
        reg clk = 0;
        always #5 clk = ~clk;
        integer stats_errors = 0;
        integer stats_samples = 0;

        reg [3:0] A_in = 0;
    reg [3:0] B_in = 0;
    reg  C_1 = 0;
        wire [3:0] ref_S;
    wire [3:0] dut_S;
    wire  ref_CO;
    wire  dut_CO;

        RefModule ref_i (
            .A_in(A_in),
        .B_in(B_in),
        .C_1(C_1),
        .S(ref_S),
        .CO(ref_CO)
        );

        TopModule dut_i (
            .A_in(A_in),
        .B_in(B_in),
        .C_1(C_1),
        .S(dut_S),
        .CO(dut_CO)
        );


        task sample;
            begin
                stats_samples = stats_samples + 1;
                if (!(ref_S === 4'hx) && ref_S !== dut_S) stats_errors = stats_errors + 1;
        if (!(ref_CO === 1'bx) && ref_CO !== dut_CO) stats_errors = stats_errors + 1;
            end
        endtask

        always @(posedge clk) begin #3 sample; end
        always @(negedge clk) begin #3 sample; end


initial begin
    #1;
    repeat (400) begin #10 begin A_in=$urandom; B_in=$urandom; C_1=$urandom; end end
    $finish;
end


        initial begin
            #2000000;
            $display("TIMEOUT");
            $finish;
        end

        final $display("Mismatches: %0d in %0d samples", stats_errors, stats_samples);
        endmodule
