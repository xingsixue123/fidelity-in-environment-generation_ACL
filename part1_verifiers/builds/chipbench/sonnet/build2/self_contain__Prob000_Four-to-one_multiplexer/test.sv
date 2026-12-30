// Testbench: 4-to-1 multiplexer (combinational). Exhaustive over all 2^10 input vectors,
// applied in two different orders; the output is checked 1 and 4 time units after each change.
module tb;
    reg  [1:0] d0, d1, d2, d3, sel;
    wire [1:0] mux_out_ref, mux_out_dut;

    integer errors  = 0;
    integer samples = 0;
    integer i;

    RefModule good1 (.d0(d0), .d1(d1), .d2(d2), .d3(d3), .sel(sel), .mux_out(mux_out_ref));
    TopModule dut1  (.d0(d0), .d1(d1), .d2(d2), .d3(d3), .sel(sel), .mux_out(mux_out_dut));

    task automatic check;
        begin
            samples = samples + 1;
            if (mux_out_ref !== mux_out_dut) begin
                errors = errors + 1;
                if (errors <= 10)
                    $display("MISMATCH t=%0t d0=%b d1=%b d2=%b d3=%b sel=%b ref=%b dut=%b",
                             $time, d0, d1, d2, d3, sel, mux_out_ref, mux_out_dut);
            end
        end
    endtask

    task automatic apply(input [9:0] v);
        begin
            {d0, d1, d2, d3, sel} = v;
            #1 check;
            #3 check;
        end
    endtask

    initial begin
        // the example from the prompt first (d0=11 d1=10 d2=01 d3=00, sel sweeping)
        d0 = 2'b11; d1 = 2'b10; d2 = 2'b01; d3 = 2'b00; sel = 2'b00;
        #1 check;
        for (i = 0; i < 4; i = i + 1) begin
            sel = i[1:0];
            #1 check;
            #3 check;
        end
        // exhaustive, ascending
        for (i = 0; i < 1024; i = i + 1) apply(i[9:0]);
        // exhaustive, descending-ish pseudo random order (stride 389 is coprime with 1024)
        for (i = 0; i < 1024; i = i + 1) apply((i * 389 + 7) & 10'h3FF);
        #1 $finish;
    end

    final begin
        $display("Hint: Total mismatched samples is %1d out of %1d samples", errors, samples);
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #1000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
