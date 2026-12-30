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

    reg [1:0] cnt;

    assign ready_a = !valid_b || ready_b;
    wire add_en = valid_a && ready_a;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            cnt      <= 2'd0;
            valid_b  <= 1'b0;
            data_out <= 10'd0;
        end else begin
            if (add_en && cnt == 2'd3) begin
                valid_b <= 1'b1;
            end else if (valid_b && ready_b) begin
                valid_b <= 1'b0;
            end

            if (add_en) begin
                if (cnt == 2'd0) begin
                    data_out <= {2'b00, data_in};
                    cnt      <= 2'd1;
                end else begin
                    data_out <= data_out + {2'b00, data_in};
                    cnt      <= cnt + 2'd1;
                end
            end
        end
    end

endmodule
