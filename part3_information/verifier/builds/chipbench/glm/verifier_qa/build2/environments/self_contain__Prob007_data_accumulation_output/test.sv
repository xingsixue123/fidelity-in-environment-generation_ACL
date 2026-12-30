`timescale 1ps/1ps
        module tb;
        reg clk = 0;
        always #5 clk = ~clk;
        integer stats_errors = 0;
        integer stats_samples = 0;

        reg  rst_n = 0;
    reg [7:0] data_in = 0;
    reg  valid_a = 0;
    reg  ready_b = 0;
        wire  ref_ready_a;
    wire  dut_ready_a;
    wire  ref_valid_b;
    wire  dut_valid_b;
    wire [9:0] ref_data_out;
    wire [9:0] dut_data_out;

        RefModule ref_i (
            .rst_n(rst_n),
        .data_in(data_in),
        .valid_a(valid_a),
        .ready_b(ready_b),
        .ready_a(ref_ready_a),
        .valid_b(ref_valid_b),
        .data_out(ref_data_out)
        );

        TopModule dut_i (
            .rst_n(rst_n),
        .data_in(data_in),
        .valid_a(valid_a),
        .ready_b(ready_b),
        .ready_a(dut_ready_a),
        .valid_b(dut_valid_b),
        .data_out(dut_data_out)
        );


        task sample;
            begin
                stats_samples = stats_samples + 1;
                if (!(ref_ready_a === 1'bx) && ref_ready_a !== dut_ready_a) stats_errors = stats_errors + 1;
        if (!(ref_valid_b === 1'bx) && ref_valid_b !== dut_valid_b) stats_errors = stats_errors + 1;
        if (!(ref_data_out === 10'hx) && ref_data_out !== dut_data_out) stats_errors = stats_errors + 1;
            end
        endtask

        always @(posedge clk) begin #3 sample; end
        always @(negedge clk) begin #3 sample; end


initial begin
    rst_n=0; data_in=0; valid_a=0; ready_b=0;
    repeat (4) @(posedge clk);
    #2 rst_n=1;
    repeat (600) begin
        #10 begin
            data_in=$urandom;
            valid_a=$urandom;
            ready_b=$urandom;
        end
    end
    #2 rst_n=0; #20; #2 rst_n=1;
    repeat (300) begin
        #10 begin
            data_in=$urandom;
            valid_a=$urandom;
            ready_b=$urandom;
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
