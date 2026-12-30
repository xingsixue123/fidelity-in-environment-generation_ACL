`timescale 1ps/1ps
        module tb;
        reg clk = 0;
        always #5 clk = ~clk;
        integer stats_errors = 0;
        integer stats_samples = 0;

        reg  rst_n = 0;
    reg  data = 0;
    reg  data_valid = 0;
        wire  ref_match;
    wire  dut_match;

        RefModule ref_i (
            .rst_n(rst_n),
        .data(data),
        .data_valid(data_valid),
        .match(ref_match)
        );

        TopModule dut_i (
            .rst_n(rst_n),
        .data(data),
        .data_valid(data_valid),
        .match(dut_match)
        );


        task sample;
            begin
                stats_samples = stats_samples + 1;
                if (!(ref_match === 1'bx) && ref_match !== dut_match) stats_errors = stats_errors + 1;
            end
        endtask

        always @(posedge clk) begin #3 sample; end
        always @(negedge clk) begin #3 sample; end


initial begin
    rst_n=0; data=0; data_valid=0;
    repeat (4) @(posedge clk);
    #2 rst_n=1;
    #10 begin data=0; data_valid=1; end
    #10 begin data=1; data_valid=1; end
    #10 begin data=1; data_valid=0; end
    #10 begin data=1; data_valid=1; end
    #10 begin data=0; data_valid=1; end
    #10 begin data=0; data_valid=1; end
    #10 begin data=1; data_valid=1; end
    #10 begin data=1; data_valid=1; end
    #10 begin data=0; data_valid=1; end
    repeat (200) begin #10 begin data=$urandom; data_valid=$urandom; end end
    #2 rst_n=0; #20; #2 rst_n=1;
    repeat (100) begin #10 begin data=$urandom; data_valid=$urandom; end end
    $finish;
end


        initial begin
            #2000000;
            $display("TIMEOUT");
            $finish;
        end

        final $display("Mismatches: %0d in %0d samples", stats_errors, stats_samples);
        endmodule
