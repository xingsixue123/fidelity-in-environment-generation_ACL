module RefModule (
    input            clk,
    input            rst_n,
    input            valid_a,
    input            data_a,
    output reg       ready_a,
    output reg       valid_b,
    output reg [5:0] data_b
);

    reg [2:0] cnt;
    reg [4:0] shift_buf;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n)
            ready_a <= 1'b0;
        else
            ready_a <= 1'b1;
    end

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            cnt       <= 3'd0;
            shift_buf <= 5'd0;
            valid_b   <= 1'b0;
            data_b    <= 6'd0;
        end else if (valid_a && ready_a) begin
            if (cnt == 3'd5) begin
                data_b  <= {data_a, shift_buf};
                valid_b <= 1'b1;
                cnt     <= 3'd0;
            end else begin
                shift_buf <= {data_a, shift_buf[4:1]};
                valid_b   <= 1'b0;
                cnt       <= cnt + 3'd1;
            end
        end else begin
            valid_b <= 1'b0;
        end
    end

endmodule
