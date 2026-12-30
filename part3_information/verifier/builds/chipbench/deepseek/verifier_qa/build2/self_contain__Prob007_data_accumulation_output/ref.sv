module RefModule (
    input  wire        clk,
    input  wire        rst_n,
    input  wire [7:0]  data_in,
    input  wire        valid_a,
    input  wire        ready_b,
    output wire        ready_a,
    output reg         valid_b,
    output reg  [9:0]  data_out
);
    reg [9:0] sum;
    reg [1:0] cnt;

    assign ready_a = rst_n && !(valid_b && !ready_b);

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            valid_b <= 1'b0;
            data_out <= 10'd0;
            sum <= 10'd0;
            cnt <= 2'd0;
        end else begin
            if (valid_b && ready_b)
                valid_b <= 1'b0;
            if (ready_a && valid_a) begin
                if (cnt == 2'd0) begin
                    sum <= {2'd0, data_in};
                    data_out <= {2'd0, data_in};
                end else begin
                    sum <= sum + {2'd0, data_in};
                    data_out <= sum + {2'd0, data_in};
                end
                if (cnt == 2'd3) begin
                    cnt <= 2'd0;
                    valid_b <= 1'b1;
                end else begin
                    cnt <= cnt + 2'd1;
                end
            end
        end
    end
endmodule
