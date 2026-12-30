`timescale 1 ps/1 ps

module tb();
    reg clk = 1'b0;
    initial forever #5 clk = ~clk;

    logic rst_n;
    logic set;
    logic [3:0] set_num;
    wire  zero_ref;
    wire  zero_dut;
    wire  [3:0] number_ref;
    wire  [3:0] number_dut;

    reg chk_en = 1'b1;   // sampling enable (stimulus may clear it, e.g. while an unspecified-type reset is active)
    integer errors = 0, samples = 0;
    integer err_zero = 0, errt_zero = 0;
    integer err_number = 0, errt_number = 0;

    RefModule  good1 (
        .clk(clk),
        .rst_n(rst_n),
        .set(set),
        .set_num(set_num),
        .zero(zero_ref),
        .number(number_ref) );

    TopModule  top_module1 (
        .clk(clk),
        .rst_n(rst_n),
        .set(set),
        .set_num(set_num),
        .zero(zero_dut),
        .number(number_dut) );

    task automatic tb_sample;
        bit bad;
        bad = 1'b0;
        if (chk_en) begin
            samples = samples + 1;
            if (zero_ref !== (zero_ref ^ zero_dut ^ zero_ref)) begin   // reference X bits = don't care
                if (err_zero == 0) errt_zero = $time;
                err_zero = err_zero + 1;
                bad = 1'b1;
            end
            if (number_ref !== (number_ref ^ number_dut ^ number_ref)) begin   // reference X bits = don't care
                if (err_number == 0) errt_number = $time;
                err_number = err_number + 1;
                bad = 1'b1;
            end
            if (bad) errors = errors + 1;
        end
    endtask

    always @(posedge clk) begin #2 tb_sample; end
    always @(negedge clk) begin #2 tb_sample; end

    task automatic tb_reset_pulse(input integer ncyc);
        @(posedge clk); #3 rst_n = 1'b0;
        repeat (ncyc) @(negedge clk);
        rst_n = 1'b1;
    endtask

    initial begin : stimulus

        integer k;
        rst_n = 1'b0; set = 1'b0; set_num = 4'd0;
        repeat (3) @(negedge clk);
        rst_n = 1'b1;
        repeat (40) @(negedge clk);
        @(negedge clk); set = 1; set_num = 4'd0; @(negedge clk); set = 0; repeat (3) @(negedge clk);
        @(negedge clk); set = 1; set_num = 4'd15; @(negedge clk); set = 0; repeat (3) @(negedge clk);
        @(negedge clk); set = 1; set_num = 4'd7; repeat (3) @(negedge clk); set = 0; repeat (3) @(negedge clk);
        for (k = 0; k < 2000; k = k + 1) begin
            @(negedge clk);
            set = ($urandom % 5 == 0); set_num = $urandom;
            if (k % 400 == 399) tb_reset_pulse(1 + $urandom % 3);
        end
        @(negedge clk); set = 0; repeat (20) @(negedge clk);
        #1 $finish;
    end

    final begin
        if (err_zero) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "zero", err_zero, errt_zero);
        else $display("Hint: Output '%s' has no mismatches.", "zero");
        if (err_number) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "number", err_number, errt_number);
        else $display("Hint: Output '%s' has no mismatches.", "number");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #1000000
        $display("TIMEOUT");
        $finish();
    end

endmodule
