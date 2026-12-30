module RefModule (
    input            clk,
    input            rst_n,
    input      [7:0] data_in,
    input            valid_a,
    input            ready_b,
    output           ready_a,
    output reg       valid_b,
    output reg [9:0] data_out
);
    reg [1:0] data_cnt;   // inputs of the current group already received

    wire take = valid_a && ready_a;

    assign ready_a = !valid_b || ready_b;   // low only while valid_b && !ready_b

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            data_cnt <= 2'd0;
            valid_b  <= 1'b0;
            data_out <= 10'd0;
        end else begin
            if (take)
                data_cnt <= data_cnt + 2'd1;            // wraps 3 -> 0
            if (take && data_cnt == 2'd3)
                valid_b <= 1'b1;
            else if (valid_b && ready_b)
                valid_b <= 1'b0;
            if (take)
                data_out <= (data_cnt == 2'd0) ? {2'b00, data_in} : data_out + data_in;
        end
    end
endmodule
