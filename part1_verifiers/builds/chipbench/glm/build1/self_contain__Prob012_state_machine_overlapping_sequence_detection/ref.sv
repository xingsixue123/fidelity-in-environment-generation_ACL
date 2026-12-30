module RefModule(
    input  logic clk,
    input  logic rst,
    input  logic data,
    output logic flag
);
    localparam int A=0, B=1, C=2, D=3, E=4;
    int state, accepted;
    always_ff @(posedge clk or negedge rst) begin
        if (!rst) state <= A;
        else case (state)
            A: state <= data ? B : A;
            B: state <= data ? B : C;
            C: state <= data ? D : A;
            D: state <= data ? E : C;
            E: state <= data ? B : C;
        endcase
    end
    always_ff @(posedge clk or negedge rst) begin
        if (!rst) accepted <= 0; else accepted <= (state == E);
    end
    always_ff @(posedge clk or negedge rst) begin
        if (!rst) flag <= 0; else flag <= accepted;
    end
endmodule
