module RefModule (
    input  logic       clk,
    input  logic       rst_n,
    input  logic       valid_a,
    input  logic       data_a,
    output logic       ready_a,
    output logic       valid_b,
    output logic [5:0] data_b
);
    logic [2:0] cnt;
    logic [4:0] buf_bits;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            ready_a <= 1'b0;
        end else begin
            ready_a <= 1'b1;
        end
    end

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            cnt      <= 3'd0;
            buf_bits <= 5'd0;
            valid_b  <= 1'b0;
            data_b   <= 6'd0;
        end else if (valid_a && ready_a) begin
            if (cnt == 3'd5) begin
                data_b  <= {data_a, buf_bits};
                valid_b <= 1'b1;
                cnt     <= 3'd0;
            end else begin
                buf_bits[cnt] <= data_a;
                valid_b       <= 1'b0;
                cnt           <= cnt + 3'd1;
            end
        end else begin
            valid_b <= 1'b0;
        end
    end
endmodule
