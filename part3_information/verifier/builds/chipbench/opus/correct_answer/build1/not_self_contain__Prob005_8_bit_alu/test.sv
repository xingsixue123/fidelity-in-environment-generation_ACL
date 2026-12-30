`timescale 1 ps/1 ps
`default_nettype wire

module tb();

    reg  [7:0] in_A;
    reg  [7:0] in_B;
    reg  [1:0] in_operation;
    wire [7:0] out_c_ref;
    wire [7:0] out_c_dut;

    integer errors = 0;      // number of mismatching samples
    integer samples = 0;     // number of samples compared
    integer err_out_c = 0, errt_out_c = 0;
    reg en_out_c = 1'b1;     // per-output compare enable
    reg chk = 1'b1;          // global compare enable

    RefModule good1 (.in_A(in_A), .in_B(in_B), .in_operation(in_operation), .out_c(out_c_ref));
    TopModule top_module1 (.in_A(in_A), .in_B(in_B), .in_operation(in_operation), .out_c(out_c_dut));

    task check;
        reg bad;
        begin
            bad = 1'b0;
            if (chk) begin
                if (en_out_c && (out_c_ref !== (out_c_ref ^ out_c_dut ^ out_c_ref))) begin
                    if (err_out_c == 0) errt_out_c = $time;
                    err_out_c = err_out_c + 1; bad = 1'b1;
                end
                samples = samples + 1;
                if (bad) errors = errors + 1;
            end
        end
    endtask


    integer i;
    initial begin
        for (i = 0; i < 4 * 4096; i = i + 1) begin
            in_operation = i % 4;
            if (i < 4 * 256) begin in_A = i / 4; in_B = (i * 37) >> 2; end
            else begin in_A = $random; in_B = $random; end
            #5 check(); #5;
        end
        for (i = 0; i < 1024; i = i + 1) begin
            in_operation = i % 4; in_A = (i & 4) ? 8'hFF : 8'h00; in_B = (i & 8) ? 8'hFF : {$random} % 3;
            #5 check(); #5;
        end
        $finish;
    end


    final begin
        if (err_out_c) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "out_c", err_out_c, errt_out_c);
        else $display("Hint: Output '%s' has no mismatches.", "out_c");
        $display("Hint: Total mismatched samples is %0d out of %0d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end

    initial begin
        #50000000;
        $display("TIMEOUT");
        $finish;
    end

endmodule
