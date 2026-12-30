module RefModule(input clk, rst_n, set, input logic [3:0] set_num,
    output logic zero, output logic [3:0] number);
    logic [3:0] count;
    always_ff @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            count <= 0; number <= 0; zero <= 0;
        end else begin
            count <= set ? set_num : count + 1;
            number <= count;
            zero <= (count == 0);
        end
    end
endmodule
