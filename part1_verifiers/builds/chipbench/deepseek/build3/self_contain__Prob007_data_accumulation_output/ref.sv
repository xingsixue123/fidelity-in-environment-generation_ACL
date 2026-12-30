module RefModule(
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
    reg [1:0] count;
    wire [9:0] next_sum = (count == 2'd0) ? {2'b0, data_in} : (sum + {2'b0, data_in});
    assign ready_a = rst_n && !(valid_b && !ready_b);

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            valid_b <= 1'b0; data_out <= 10'd0; sum <= 10'd0; count <= 2'd0;
        end else begin
            if (valid_b && ready_b) valid_b <= 1'b0;
            if (valid_a && ready_a) begin
                sum <= next_sum;
                data_out <= next_sum;
                if (count == 2'd3) begin
                    valid_b <= 1'b1;
                    count <= 2'd0;
                end else count <= count + 2'd1;
            end
        end
    end
endmodule
