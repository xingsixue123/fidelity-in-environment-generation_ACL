module RefModule(
    input  wire       clk,
    input  wire       rst_n,
    input  wire       valid_a,
    input  wire       data_a,
    output reg        ready_a,
    output reg        valid_b,
    output reg  [5:0] data_b
);
    reg [5:0] buffer;
    reg [2:0] count;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            ready_a <= 1'b0; valid_b <= 1'b0; data_b <= 6'd0; buffer <= 6'd0; count <= 3'd0;
        end else begin
            ready_a <= 1'b1;
            valid_b <= 1'b0;
            if (ready_a && valid_a) begin
                buffer <= {data_a, buffer[5:1]};
                if (count == 3'd5) begin
                    data_b <= {data_a, buffer[5:1]};
                    valid_b <= 1'b1;
                    count <= 3'd0;
                end else begin
                    count <= count + 3'd1;
                end
            end
        end
    end
endmodule
