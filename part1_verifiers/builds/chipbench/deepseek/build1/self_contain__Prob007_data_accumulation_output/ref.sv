module RefModule(
    input  clk,
    input  rst_n,
    input  [7:0] data_in,
    input  valid_a,
    input  ready_b,
    output ready_a,
    output reg valid_b,
    output reg [9:0] data_out
);
    reg [9:0] sum;
    reg [1:0] cnt;
    assign ready_a = ~(valid_b && !ready_b);
    wire accept = valid_a && ready_a;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            sum <= 10'd0;
            cnt <= 2'd0;
            valid_b <= 1'b0;
            data_out <= 10'd0;
        end else begin
            if (valid_b && ready_b) valid_b <= 1'b0;
            if (accept) begin
                if (cnt == 2'd0) begin
                    sum <= {2'b0, data_in};
                    data_out <= {2'b0, data_in};
                    cnt <= 2'd1;
                end else if (cnt == 2'd3) begin
                    data_out <= sum + {2'b0, data_in};
                    valid_b <= 1'b1;
                    cnt <= 2'd0;
                    sum <= 10'd0;
                end else begin
                    sum <= sum + {2'b0, data_in};
                    data_out <= sum + {2'b0, data_in};
                    cnt <= cnt + 2'd1;
                end
            end
        end
    end
endmodule
