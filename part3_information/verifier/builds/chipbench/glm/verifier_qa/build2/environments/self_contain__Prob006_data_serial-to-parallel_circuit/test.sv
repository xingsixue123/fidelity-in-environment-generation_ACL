`timescale 1ps/1ps
        module tb;
        reg clk = 0;
        always #5 clk = ~clk;
        integer stats_errors = 0;
        integer stats_samples = 0;

        reg  rst_n = 0;
    reg  valid_a = 0;
    reg  data_a = 0;
        wire  ref_ready_a;
    wire  dut_ready_a;
    wire  ref_valid_b;
    wire  dut_valid_b;
    wire [5:0] ref_data_b;
    wire [5:0] dut_data_b;

        RefModule ref_i (
            .rst_n(rst_n),
        .valid_a(valid_a),
        .data_a(data_a),
        .ready_a(ref_ready_a),
        .valid_b(ref_valid_b),
        .data_b(ref_data_b)
        );

        TopModule dut_i (
            .rst_n(rst_n),
        .valid_a(valid_a),
        .data_a(data_a),
        .ready_a(dut_ready_a),
        .valid_b(dut_valid_b),
        .data_b(dut_data_b)
        );


        task sample;
            begin
                stats_samples = stats_samples + 1;
                if (!(ref_ready_a === 1'bx) && ref_ready_a !== dut_ready_a) stats_errors = stats_errors + 1;
        if (!(ref_valid_b === 1'bx) && ref_valid_b !== dut_valid_b) stats_errors = stats_errors + 1;
        if (!(ref_data_b === 6'hx) && ref_data_b !== dut_data_b) stats_errors = stats_errors + 1;
            end
        endtask

        always @(posedge clk) begin #3 sample; end
        always @(negedge clk) begin #3 sample; end


initial begin
    rst_n=0; valid_a=0; data_a=0;
    repeat (4) @(posedge clk);
    #2 rst_n=1;
    #10 begin valid_a=1; data_a=0; end
    #10 begin data_a=1; end
    #10 begin data_a=0; end
    #10 begin data_a=1; end
    #10 begin data_a=0; end
    #10 begin data_a=1; end
    #10 begin valid_a=0; end
    repeat (10) @(posedge clk);
    repeat (150) begin #10 begin valid_a=$urandom; data_a=$urandom; end end
    #2 rst_n=0; #20; #2 rst_n=1;
    repeat (150) begin #10 begin valid_a=$urandom; data_a=$urandom; end end
    $finish;
end


        initial begin
            #2000000;
            $display("TIMEOUT");
            $finish;
        end

        final $display("Mismatches: %0d in %0d samples", stats_errors, stats_samples);
        endmodule
