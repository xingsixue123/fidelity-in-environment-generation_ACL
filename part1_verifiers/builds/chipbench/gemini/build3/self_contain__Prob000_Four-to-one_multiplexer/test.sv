`timescale 1ps/1ps

module tb;

    reg  [1:0] d0;
    reg  [1:0] d1;
    reg  [1:0] d2;
    reg  [1:0] d3;
    reg  [1:0] sel;

    wire [1:0] mux_out_ref;
    wire [1:0] mux_out_dut;

    RefModule u_ref (
        .d0      (d0),
        .d1      (d1),
        .d2      (d2),
        .d3      (d3),
        .sel     (sel),
        .mux_out (mux_out_ref)
    );

    TopModule u_dut (
        .d0      (d0),
        .d1      (d1),
        .d2      (d2),
        .d3      (d3),
        .sel     (sel),
        .mux_out (mux_out_dut)
    );

    int errors = 0;
    int samples = 0;

    wire tb_match = (mux_out_ref === (mux_out_ref ^ mux_out_dut ^ mux_out_ref));

    task automatic apply_and_check(
        input [1:0] t_d0,
        input [1:0] t_d1,
        input [1:0] t_d2,
        input [1:0] t_d3,
        input [1:0] t_sel
    );
        begin
            d0  = t_d0;
            d1  = t_d1;
            d2  = t_d2;
            d3  = t_d3;
            sel = t_sel;
            #10;
            samples++;
            if (!tb_match) begin
                if (errors < 10)
                    $display("Mismatch at time %0t: d0=%b d1=%b d2=%b d3=%b sel=%b | ref=%b dut=%b",
                             $time, d0, d1, d2, d3, sel, mux_out_ref, mux_out_dut);
                errors++;
            end
        end
    endtask

    integer i;

    initial begin
        // Waveform example from specification
        apply_and_check(2'b11, 2'b10, 2'b01, 2'b00, 2'b00);
        apply_and_check(2'b11, 2'b10, 2'b01, 2'b00, 2'b01);
        apply_and_check(2'b11, 2'b10, 2'b01, 2'b00, 2'b10);
        apply_and_check(2'b11, 2'b10, 2'b01, 2'b00, 2'b11);

        // Exhaustive test of all 1024 input combinations
        for (i = 0; i < 1024; i = i + 1) begin
            apply_and_check(i[9:8], i[7:6], i[5:4], i[3:2], i[1:0]);
        end

        #10 $finish;
    end

    final begin
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end

    initial begin
        #1000000;
        $display("TIMEOUT");
        $finish;
    end

endmodule
