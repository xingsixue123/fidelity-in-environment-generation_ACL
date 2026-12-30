`timescale 1ps/1ps
        module tb;
        reg clk = 0;
        always #5 clk = ~clk;
        integer stats_errors = 0;
        integer stats_samples = 0;

        reg  rst_n = 0;
    reg  valid_in = 0;
    reg [23:0] data_in = 0;
        wire  ref_valid_out;
    wire  dut_valid_out;
    wire [127:0] ref_data_out;
    wire [127:0] dut_data_out;

        RefModule ref_i (
            .rst_n(rst_n),
        .valid_in(valid_in),
        .data_in(data_in),
        .valid_out(ref_valid_out),
        .data_out(ref_data_out)
        );

        TopModule dut_i (
            .rst_n(rst_n),
        .valid_in(valid_in),
        .data_in(data_in),
        .valid_out(dut_valid_out),
        .data_out(dut_data_out)
        );


        task sample;
            begin
                stats_samples = stats_samples + 1;
                if (!(ref_valid_out === 1'bx) && ref_valid_out !== dut_valid_out) stats_errors = stats_errors + 1;
        if (!(ref_data_out === 128'hx) && ref_data_out !== dut_data_out) stats_errors = stats_errors + 1;
            end
        endtask

        always @(posedge clk) begin #3 sample; end
        always @(negedge clk) begin #3 sample; end


initial begin
    rst_n=0; valid_in=0; data_in=0;
    repeat (4) @(posedge clk);
    #2 rst_n=1;
    repeat (500) begin #10 begin valid_in=$urandom; data_in=$urandom; end end
    #2 rst_n=0; #20; #2 rst_n=1;
    repeat (500) begin #10 begin valid_in=$urandom; data_in=$urandom; end end
    $finish;
end


        initial begin
            #2000000;
            $display("TIMEOUT");
            $finish;
        end

        final $display("Mismatches: %0d in %0d samples", stats_errors, stats_samples);
        endmodule
