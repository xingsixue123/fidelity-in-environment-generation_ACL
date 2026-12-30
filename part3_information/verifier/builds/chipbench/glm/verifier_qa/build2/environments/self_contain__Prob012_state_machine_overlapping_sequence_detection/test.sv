`timescale 1ps/1ps
        module tb;
        reg clk = 0;
        always #5 clk = ~clk;
        integer stats_errors = 0;
        integer stats_samples = 0;

        reg  rst = 0;
    reg  data = 0;
        wire  ref_flag;
    wire  dut_flag;

        RefModule ref_i (
            .rst(rst),
        .data(data),
        .flag(ref_flag)
        );

        TopModule dut_i (
            .rst(rst),
        .data(data),
        .flag(dut_flag)
        );


        task sample;
            begin
                stats_samples = stats_samples + 1;
                if (!(ref_flag === 1'bx) && ref_flag !== dut_flag) stats_errors = stats_errors + 1;
            end
        endtask

        always @(posedge clk) begin #3 sample; end
        always @(negedge clk) begin #3 sample; end


initial begin
    rst=0; data=0;
    repeat (4) @(posedge clk);
    #2 rst=1;
    #10 data=1; #10 data=0; #10 data=1; #10 data=1; #10 data=0; #10 data=1; #10 data=1; #10 data=1;
    repeat (200) begin #10 data=$urandom; end
    #2 rst=0; #20; #2 rst=1;
    repeat (200) begin #10 data=$urandom; end
    $finish;
end


        initial begin
            #2000000;
            $display("TIMEOUT");
            $finish;
        end

        final $display("Mismatches: %0d in %0d samples", stats_errors, stats_samples);
        endmodule
