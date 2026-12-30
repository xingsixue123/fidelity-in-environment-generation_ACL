`timescale 1ps/1ps
        module tb;
        reg clk = 0;
        always #5 clk = ~clk;
        integer stats_errors = 0;
        integer stats_samples = 0;

        reg  rst = 0;
    reg  signed_div_i = 0;
    reg [31:0] opdata1_i = 0;
    reg [31:0] opdata2_i = 0;
    reg  start_i = 0;
    reg  annul_i = 0;
        wire [63:0] ref_result_o;
    wire [63:0] dut_result_o;
    wire  ref_ready_o;
    wire  dut_ready_o;

        RefModule ref_i (
            .rst(rst),
        .signed_div_i(signed_div_i),
        .opdata1_i(opdata1_i),
        .opdata2_i(opdata2_i),
        .start_i(start_i),
        .annul_i(annul_i),
        .result_o(ref_result_o),
        .ready_o(ref_ready_o)
        );

        TopModule dut_i (
            .rst(rst),
        .signed_div_i(signed_div_i),
        .opdata1_i(opdata1_i),
        .opdata2_i(opdata2_i),
        .start_i(start_i),
        .annul_i(annul_i),
        .result_o(dut_result_o),
        .ready_o(dut_ready_o)
        );


        task sample;
            begin
                stats_samples = stats_samples + 1;
                if (!(ref_result_o === 64'hx) && ref_result_o !== dut_result_o) stats_errors = stats_errors + 1;
        if (!(ref_ready_o === 1'bx) && ref_ready_o !== dut_ready_o) stats_errors = stats_errors + 1;
            end
        endtask

        always @(posedge clk) begin #3 sample; end
        always @(negedge clk) begin #3 sample; end


initial begin
    rst = 1; signed_div_i = 0; opdata1_i = 0; opdata2_i = 1; start_i = 0; annul_i = 0;
    repeat (4) @(posedge clk);
    #2 begin rst = 0; opdata1_i = 32'd100; opdata2_i = 32'd7; start_i = 1; end
    repeat (40) @(posedge clk);
    #2 start_i = 0;
    repeat (3) @(posedge clk);
    #2 begin opdata1_i = 32'd17; opdata2_i = 32'd0; start_i = 1; end
    repeat (6) @(posedge clk);
    #2 start_i = 0;
    repeat (3) @(posedge clk);
    repeat (100) begin
        #10 begin
            signed_div_i = $urandom;
            opdata1_i = $urandom;
            opdata2_i = $urandom;
            start_i = $urandom;
            annul_i = $urandom;
        end
    end
    $finish;
end


        initial begin
            #2000000;
            $display("TIMEOUT");
            $finish;
        end

        final $display("Mismatches: %0d in %0d samples", stats_errors, stats_samples);
        endmodule
