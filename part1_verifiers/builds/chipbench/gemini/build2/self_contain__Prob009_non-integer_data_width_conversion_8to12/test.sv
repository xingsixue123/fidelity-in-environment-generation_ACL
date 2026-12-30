`timescale 1 ps/1 ps

module tb();

    typedef struct packed {
        int errors;
        int errortime;
        int clocks;
    } stats;

    stats stats1;

    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic       rst_n, valid_in;
    logic [7:0] data_in;

    wire        valid_out_ref, valid_out_dut;
    wire [11:0] data_out_ref,  data_out_dut;

    RefModule good1 (
        .clk       (clk),
        .rst_n     (rst_n),
        .valid_in  (valid_in),
        .data_in   (data_in),
        .valid_out (valid_out_ref),
        .data_out  (data_out_ref)
    );

    TopModule top_module1 (
        .clk       (clk),
        .rst_n     (rst_n),
        .valid_in  (valid_in),
        .data_in   (data_in),
        .valid_out (valid_out_dut),
        .data_out  (data_out_dut)
    );

    wire [12:0] ref_vec = {valid_out_ref, data_out_ref};
    wire [12:0] dut_vec = {valid_out_dut, data_out_dut};
    wire tb_match = (ref_vec === (ref_vec ^ dut_vec ^ ref_vec));

    integer seed;

    initial begin
        seed = 32'h0909_4680;
        rst_n = 1'b0; valid_in = 1'b1; data_in = 8'hFF;

        repeat (2) @(posedge clk);
        rst_n <= 1'b1;

        // 1. Continuous stream of 9 bytes (3 groups -> 6 outputs)
        @(posedge clk); valid_in <= 1'b1; data_in <= 8'h12;
        @(posedge clk); data_in <= 8'h34; // out: 123
        @(posedge clk); data_in <= 8'h56; // out: 456
        @(posedge clk); data_in <= 8'hAB;
        @(posedge clk); data_in <= 8'hCD; // out: ABC
        @(posedge clk); data_in <= 8'hEF; // out: DEF
        @(posedge clk); data_in <= 8'h80;
        @(posedge clk); data_in <= 8'h0F; // out: 800
        @(posedge clk); data_in <= 8'hF0; // out: FF0
        @(posedge clk); valid_in <= 1'b0; data_in <= 8'h99;
        repeat (3) @(posedge clk);

        // 2. Group with valid_in=0 gaps between each byte
        @(posedge clk); valid_in <= 1'b1; data_in <= 8'h5A;
        @(posedge clk); valid_in <= 1'b0; data_in <= 8'h11;
        @(posedge clk); valid_in <= 1'b1; data_in <= 8'hC3; // out: 5AC
        @(posedge clk); valid_in <= 1'b0; data_in <= 8'h22;
        @(posedge clk); valid_in <= 1'b0; data_in <= 8'h33;
        @(posedge clk); valid_in <= 1'b1; data_in <= 8'h7E; // out: 37E
        @(posedge clk); valid_in <= 1'b0;
        repeat (3) @(posedge clk);

        // 3. Async reset mid-group (after 2nd byte while valid_out==1!)
        @(posedge clk); valid_in <= 1'b1; data_in <= 8'hAA;
        @(posedge clk); valid_in <= 1'b1; data_in <= 8'hBB;
        @(posedge clk); valid_in <= 1'b0; // valid_out is high here!
        @(negedge clk);
        rst_n <= 1'b0;
        @(posedge clk);
        rst_n <= 1'b1;
        // First input after reset starts a new group
        @(posedge clk); valid_in <= 1'b1; data_in <= 8'h42;
        @(posedge clk); valid_in <= 1'b1; data_in <= 8'h98;
        @(posedge clk); valid_in <= 1'b1; data_in <= 8'h76;

        // 4. Randomized stress
        repeat (300) begin
            @(posedge clk);
            valid_in <= (($unsigned($random(seed)) % 3) != 0);
            data_in  <= $random(seed);
        end

        @(posedge clk); valid_in <= 1'b0;
        repeat (3) @(posedge clk);
        @(negedge clk);
        #2 $finish;
    end

    always @(posedge clk, negedge clk) begin
        #1;
        stats1.clocks++;
        if (!tb_match) begin
            if (stats1.errors == 0) stats1.errortime = $time;
            stats1.errors++;
        end
    end

    final begin
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %0d in %0d samples", stats1.errors, stats1.clocks);
    end

    initial begin
        #1000000
        $display("TIMEOUT");
        $finish();
    end

endmodule
