module RefModule(
    input  logic clk,
    input  logic rst_n,
    input  logic valid_a,
    input  logic data_a,
    output logic ready_a,
    output logic valid_b,
    output logic [5:0] data_b
);
    int count;
    logic [5:0] accum;
    always_ff @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin ready_a <= 0; valid_b <= 0; data_b <= 0; count <= 0; accum <= 0; end
        else begin
            ready_a <= 1;
            valid_b <= 0;
            if (valid_a && ready_a) begin
                accum[count] <= data_a;
                count <= count + 1;
                if (count == 5) begin valid_b <= 1; data_b <= {data_a, accum[4:0]}; count <= 0; end
            end
        end
    end
endmodule
