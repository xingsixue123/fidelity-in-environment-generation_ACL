module RefModule(
    input clk,
    input rst_n,
    input [7:0] data_in,
    input valid_a,
    input ready_b,
    output ready_a,
    output reg valid_b,
    output reg [9:0] data_out
);
    reg [1:0] cnt;
    reg [9:0] sum;
    assign ready_a = !(valid_b && !ready_b);
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            cnt <= 0; sum <= 0; data_out <= 0; valid_b <= 0;
        end else begin
            if (valid_b && ready_b) valid_b <= 1'b0;
            if (valid_a && ready_a) begin
                if (cnt == 2'd3) begin
                    data_out <= sum + {2'b00, data_in};
                    sum <= 10'd0;
                    cnt <= 2'd0;
                    valid_b <= 1'b1;
                end else if (cnt == 2'd0) begin
                    data_out <= {2'b00, data_in};
                    sum <= {2'b00, data_in};
                    cnt <= cnt + 1'b1;
                end else begin
                    data_out <= sum + {2'b00, data_in};
                    sum <= sum + {2'b00, data_in};
                    cnt <= cnt + 1'b1;
                end
            end
        end
    end
endmodule
