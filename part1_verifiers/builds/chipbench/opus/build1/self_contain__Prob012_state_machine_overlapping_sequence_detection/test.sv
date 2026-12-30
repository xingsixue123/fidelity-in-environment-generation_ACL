`timescale 1 ps/1 ps

module tb();
    reg clk = 1'b0;
    initial forever #5 clk = ~clk;

    logic rst;
    logic data;
    wire  flag_ref;
    wire  flag_dut;

    reg chk_en = 1'b1;   // sampling enable (stimulus may clear it, e.g. while an unspecified-type reset is active)
    integer errors = 0, samples = 0;
    integer err_flag = 0, errt_flag = 0;

    RefModule  good1 (
        .clk(clk),
        .rst(rst),
        .data(data),
        .flag(flag_ref) );

    TopModule  top_module1 (
        .clk(clk),
        .rst(rst),
        .data(data),
        .flag(flag_dut) );

    task automatic tb_sample;
        bit bad;
        bad = 1'b0;
        if (chk_en) begin
            samples = samples + 1;
            if (flag_ref !== (flag_ref ^ flag_dut ^ flag_ref)) begin   // reference X bits = don't care
                if (err_flag == 0) errt_flag = $time;
                err_flag = err_flag + 1;
                bad = 1'b1;
            end
            if (bad) errors = errors + 1;
        end
    endtask

    always @(posedge clk) begin #2 tb_sample; end
    always @(negedge clk) begin #2 tb_sample; end

    task automatic send(input [31:0] bits, input integer n);
        integer j;
        for (j = n - 1; j >= 0; j = j - 1) begin @(negedge clk); data = bits[j]; end
    endtask
    task automatic tb_reset_pulse(input integer ncyc);
        @(negedge clk); rst = 1'b0; chk_en = 1'b0;
        repeat (ncyc) @(negedge clk);
        rst = 1'b1; chk_en = 1'b1;
    endtask

    initial begin : stimulus

        integer k;
        chk_en = 1'b0; rst = 1'b0; data = 1'b0;
        repeat (3) @(negedge clk);
        rst = 1'b1; chk_en = 1'b1;
        send(8'b1011_0111, 8); send(4'b0000, 4);     // example of the prompt: detected twice
        send(7'b1011011, 7); send(4'b0000, 4);       // 1011011: two overlapping detections
        send(10'b1011101011, 10); send(3'b000, 3);
        send(4'b1011, 4); send(4'b1011, 4); send(2'b00, 2);
        for (k = 0; k < 2500; k = k + 1) begin
            case ($urandom % 5)
                0: send(4'b1011, 4);
                1: send(3'b101, 3);
                default: send($urandom, 1 + $urandom % 3);
            endcase
            if (k % 500 == 499) tb_reset_pulse(1 + $urandom % 3);
        end
        send(0, 4);
        #1 $finish;
    end

    final begin
        if (err_flag) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "flag", err_flag, errt_flag);
        else $display("Hint: Output '%s' has no mismatches.", "flag");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #2000000
        $display("TIMEOUT");
        $finish();
    end

endmodule
