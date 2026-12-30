`timescale 1 ps/1 ps
`default_nettype wire

module tb();

    reg  [1:0] d0;
    reg  [1:0] d1;
    reg  [1:0] d2;
    reg  [1:0] d3;
    reg  [1:0] sel;
    wire [1:0] mux_out_ref;
    wire [1:0] mux_out_dut;

    integer errors = 0;      // number of mismatching samples
    integer samples = 0;     // number of samples compared
    integer err_mux_out = 0, errt_mux_out = 0;
    reg en_mux_out = 1'b1;     // per-output compare enable
    reg chk = 1'b1;          // global compare enable

    RefModule good1 (.d0(d0), .d1(d1), .d2(d2), .d3(d3), .sel(sel), .mux_out(mux_out_ref));
    TopModule top_module1 (.d0(d0), .d1(d1), .d2(d2), .d3(d3), .sel(sel), .mux_out(mux_out_dut));

    task check;
        reg bad;
        begin
            bad = 1'b0;
            if (chk) begin
                if (en_mux_out && (mux_out_ref !== (mux_out_ref ^ mux_out_dut ^ mux_out_ref))) begin
                    if (err_mux_out == 0) errt_mux_out = $time;
                    err_mux_out = err_mux_out + 1; bad = 1'b1;
                end
                samples = samples + 1;
                if (bad) errors = errors + 1;
            end
        end
    endtask


    integer i;
    initial begin
        for (i = 0; i < 1024; i = i + 1) begin
            {sel, d3, d2, d1, d0} = {i[1:0], i[9:2]};
            #5 check(); #5;
        end
        d0 = 2'b11; d1 = 2'b10; d2 = 2'b01; d3 = 2'b00;
        for (i = 0; i < 8; i = i + 1) begin sel = i; #5 check(); #5; end
        for (i = 0; i < 1000; i = i + 1) begin {sel, d3, d2, d1, d0} = $random; #5 check(); #5; end
        $finish;
    end


    final begin
        if (err_mux_out) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "mux_out", err_mux_out, errt_mux_out);
        else $display("Hint: Output '%s' has no mismatches.", "mux_out");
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
