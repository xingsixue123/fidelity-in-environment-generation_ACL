// Testbench: 8-bit -> 12-bit data width conversion (groups of three bytes -> two 12-bit words), async active-low reset.
module tb;
    reg clk = 1'b0;
    always #5 clk = ~clk;                 // posedge at 5, 15, 25, ...

    reg        rst_n    = 1'b1;
    reg        valid_in = 1'b0;
    reg [7:0]  data_in  = 8'd0;

    wire        vo_r, vo_d;
    wire [11:0] do_r, do_d;

    RefModule u_ref (.clk(clk), .rst_n(rst_n), .valid_in(valid_in), .data_in(data_in),
                     .valid_out(vo_r), .data_out(do_r));
    TopModule u_dut (.clk(clk), .rst_n(rst_n), .valid_in(valid_in), .data_in(data_in),
                     .valid_out(vo_d), .data_out(do_d));

    integer errors = 0, samples = 0, shown = 0;
    integer e_valid = 0, e_data = 0;

    task chk;
        begin
            samples = samples + 1;
            if ({vo_r, do_r} !== {vo_d, do_d}) begin
                errors = errors + 1;
                if (vo_r !== vo_d) e_valid = e_valid + 1;
                if (do_r !== do_d) e_data  = e_data + 1;
                if (shown < 10) begin
                    shown = shown + 1;
                    $display("MISMATCH t=%0t rst_n=%b vin=%b din=%h : ref(valid=%b data=%h) dut(valid=%b data=%h)",
                             $time, rst_n, valid_in, data_in, vo_r, do_r, vo_d, do_d);
                end
            end
        end
    endtask

    // One cycle. Entry/exit time is posedge+3.
    // rmode 0: plain; 1: short async reset pulse between edges; 2: assert reset (stays low); 3: release reset
    task cyc(input v, input [7:0] d, input integer rmode);
        begin
            valid_in = v; data_in = d;
            case (rmode)
                1: begin rst_n = 1'b0; #2 chk; #1 rst_n = 1'b1; #1 chk; #1 chk; end   // P+5, release P+6, P+7, P+8
                2: begin rst_n = 1'b0; #2 chk; #3 chk; end                              // P+5, P+8
                3: begin rst_n = 1'b1; #5 chk; end                                      // P+8
                default: begin #5 chk; end                                              // P+8
            endcase
            @(posedge clk); #2 chk; #1;
        end
    endtask

    task rst_hold(input integer k);
        integer i;
        begin
            cyc($urandom, $urandom, 2);
            for (i = 1; i < k; i = i + 1) cyc($urandom, $urandom, 0);
            cyc($urandom, $urandom, 3);
        end
    endtask

    task rnd(input integer n, input integer pv);
        integer i;
        begin
            for (i = 0; i < n; i = i + 1) cyc(($urandom_range(0, 99) < pv), $urandom, 0);
        end
    endtask

    task rnd_rst(input integer n, input integer pv, input integer prst);
        integer i, r;
        begin
            for (i = 0; i < n; i = i + 1) begin
                r = $urandom_range(0, 999);
                if (r < prst) begin
                    case ($urandom_range(0, 3))
                        0, 1: cyc(($urandom_range(0, 99) < pv), $urandom, 1);
                        2:    rst_hold(1);
                        3:    rst_hold($urandom_range(2, 4));
                    endcase
                end else if (vo_r === 1'b1 && r < prst + 120) begin
                    if ($urandom_range(0, 1)) cyc(($urandom_range(0, 99) < pv), $urandom, 1);
                    else rst_hold(1);
                end else
                    cyc(($urandom_range(0, 99) < pv), $urandom, 0);
            end
        end
    endtask

    integer k, j;
    initial begin
        // initial reset (async: falling edge at t=1, away from any clock edge)
        #1 rst_n = 1'b0;
        #2 chk;                              // t=3: outputs must already be 0
        @(posedge clk); #2 chk; #1;          // t=8 = posedge+3
        cyc(1, 8'hA5, 0); cyc(1, 8'h5A, 0); cyc(1, 8'hC3, 0);   // inputs during reset are ignored
        cyc(1, 8'hFF, 3);                    // release with valid_in high: this byte is the first of a group
        for (k = 0; k < 60; k = k + 1) cyc(1, k * 37 + 5, 0);
        for (k = 0; k < 12; k = k + 1) cyc(1, 8'hFF, 0);
        for (k = 0; k < 12; k = k + 1) cyc(1, 8'h00, 0);
        for (k = 0; k < 12; k = k + 1) cyc(1, (k % 2) ? 8'hAA : 8'h55, 0);
        // data present but valid low
        for (k = 0; k < 10; k = k + 1) cyc(0, 8'h3C, 0);
        // single inputs separated by idle cycles (groups straddle the gaps)
        for (k = 0; k < 24; k = k + 1) begin cyc(1, 8'h10 + k * 11, 0); cyc(0, 8'hEE, 0); cyc(0, 8'h11, 0); end
        // all gap lengths between consecutive inputs of a group
        for (k = 0; k < 8; k = k + 1) begin
            cyc(1, 8'hC0 + k, 0);
            for (j = 0; j < k; j = j + 1) cyc(0, 8'hFF, 0);
            cyc(1, 8'h5D + k * 3, 0);
            for (j = 0; j < (7 - k); j = j + 1) cyc(0, 8'h00, 0);
            cyc(1, 8'hE7 - k, 0);
            cyc(0, 8'h00, 0);
        end
        // reset (pulse between edges) after 1 or 2 inputs of a group; first inputs after it start a new group
        for (k = 1; k <= 2; k = k + 1) begin
            for (j = 0; j < k; j = j + 1) cyc(1, 8'h81 + j * 16 + k, 0);
            cyc(0, 8'h00, 1);
            for (j = 0; j < 7; j = j + 1) cyc(1, 8'h42 + j * 29, 0);
            cyc(0, 8'h00, 0); cyc(0, 8'h00, 0);
        end
        // reset (pulse) with every group position, immediately followed by inputs
        for (k = 0; k < 3; k = k + 1) begin
            for (j = 0; j < k; j = j + 1) cyc(1, 8'hD1 + j, 0);
            cyc(1, 8'h99, 1);                       // pulse in a cycle that presents valid data (edge is not covered by the pulse)
            for (j = 0; j < 6; j = j + 1) cyc(1, 8'h30 + j * 41 + k, 0);
        end
        // reset held over edges after 1 / 2 inputs, release with valid_in high
        for (k = 1; k <= 4; k = k + 1) begin
            cyc(1, 8'h91, 0);
            if (k > 2) cyc(1, 8'h19, 0);
            rst_hold(k);
            cyc(1, 8'h67, 0); cyc(1, 8'h76, 0); cyc(1, 8'h8B, 0); cyc(1, 8'hB8, 0); cyc(0, 8'h00, 0);
        end
        // reset while valid_out is high (cycle after the 2nd / 3rd input)
        for (k = 0; k < 8; k = k + 1) begin
            cyc(1, 8'hAB, 0); cyc(1, 8'hCD, 0);
            if (k >= 4) cyc(1, 8'hEF, 0);
            if (k % 2) cyc(0, 8'h00, 1); else rst_hold(1 + k % 3);
            cyc(1, 8'h12, 0); cyc(1, 8'h34, 0); cyc(1, 8'h56, 0); cyc(0, 8'h00, 0);
        end
        // random phases
        rnd(2000, 100);
        rnd(2000, 70);
        rnd(2000, 30);
        rnd(1000, 10);
        rnd_rst(5000, 100, 6);
        rnd_rst(5000, 60, 10);
        rnd_rst(4000, 85, 25);
        rnd_rst(3000, 40, 15);
        rnd(300, 100);
        #1 $finish;
    end

    final begin
        $display("Hint: valid_out mismatches=%0d data_out mismatches=%0d", e_valid, e_data);
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end

    initial begin
        #100000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
